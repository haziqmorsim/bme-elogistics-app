"""1D28 · the stage of a fee that says itself where it is: at the site, or the insurance of the cargo. Synthetic only."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'backend'))
import fee_codes  # noqa: E402

n = 0
def code(t, first='', **doc):
    d = {'fees': [{'description': t, 'code': first}], 'origin': 'Boilermech, Subang', 'dest': 'Jakarta, Indonesia', **doc}
    fee_codes.refine({'invoices': [d]}, fee_codes.NAMES)
    return d['fees'][0]['code']


for t, first, want in (('Crane at site', '04F', '08A'), ('Mobile crane 50T on-site', '04F', '08A'), ('Unloading at site', '03B', '08A'), ('Forklift at customer site', '03B', '08A'),
                       ('Crane for vessel loading at port', '04F', '04F'), ('Mobile crane', '04F', '04F'), ('Crane lorry loading at factory', '04F', '01B'), ('Unloading at warehouse', '03B', '03B'),
                       ('40ft trailer to site', '02G', '02B'), ('Marine cargo insurance', '04C', '05C'), ('Insurance handling fee', '04C', '04C')):
    got = code(t, first)
    assert got == want, (t, got, want)
    n += 1
print(n, 'checks passed')
