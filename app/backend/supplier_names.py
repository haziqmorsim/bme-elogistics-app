"""1D21 · One supplier has one name in the fee records.

A job says "Haulier Two Example", the invoice prints "HAULIER TWO EXAMPLE SDN BHD", the records of the last years say "H2E": three
bars in Insights, three totals for one company. A fee that comes in from an invoice takes the name the records use already.
Only the same company name counts (Sdn Bhd, (M), Berhad … left out) — never one that only looks alike. The name printed on the
invoice stays with the fee (supplierFull)."""
import collections


def _plain(name):
    import invoice_verification
    return ' '.join(invoice_verification._company_parts(name)[0])


def as_recorded(name, recorded, full=''):
    """recorded: [(supplier, full name)] of the fees that are there. The name of this supplier as they write it, else `name`."""
    name = str(name or '').strip()
    recorded = [(str(s or '').strip(), str(f or '').strip()) for s, f in recorded]
    if not name or any(s == name for s, _ in recorded):
        return name
    want = {_plain(x) for x in (name, full) if x} - {''}
    known, count = {}, collections.Counter()
    for s, f in recorded:
        if not s:
            continue
        for x in (s, f):
            if x and x not in known:
                known[x] = _plain(x)
        if known.get(s) in want or known.get(f) in want:
            count[s] += 1
    return count.most_common(1)[0][0] if count else name
