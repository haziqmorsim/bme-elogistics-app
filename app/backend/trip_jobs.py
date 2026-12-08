"""1C64 · one lorry, several jobs — and several drops.

A trip (one lorry, one run) can carry the goods of more than one job: two projects on one lorry to the same site, or a
lorry that unloads at one place and then goes on to the next. The trip stays one record (one driver, one set of photos,
one haulier invoice) and lists:

  stops — the drops before the last one, in order (the last drop is the trip's own "To"); each with its place and the
          road km from the start (worked out on the page from the route engine)
  jobs  — what is carried for whom: project, work order, DO, customer / consignee, cargo, weight, the deck length it
          takes (ft), m³, pieces, the size of the biggest piece, and where it is unloaded
  split — how the trip's cost is shared between the jobs

How the cost is shared (the same in Python and in bm_jobs.js — tests keep them equal):
  auto   — one drop for all jobs: by weight (m³ when the weights are missing, equal when both are);
           different drops: by weight × road km to the job's drop (t·km); km only when weights are missing
  weight · ft (deck length) · cbm · tkm · km · equal · manual (the % typed for each job, which must add up to 100)
A charge that belongs to one drop (an extra drop fee) goes to the jobs unloaded there only."""
import math
import re
import uuid

MAX_JOBS = 12
MAX_STOPS = 8
BASES = ('auto', 'weight', 'ft', 'cbm', 'tkm', 'km', 'equal', 'manual')
BASIS_LABEL = {'weight': 'by weight', 'ft': 'by deck length (ft)', 'cbm': 'by volume (m³)', 'tkm': 'by weight × distance (t·km)', 'km': 'by distance',
               'equal': 'equally', 'manual': 'by the % typed'}


def _clean(v, n=200):
    return re.sub(r'\s+', ' ', str(v or '')).strip()[:n]


def _num(v, lo=0.0, hi=1e9):
    try:
        x = float(str(v).replace(',', '').strip())
    except (TypeError, ValueError):
        return None
    return round(x, 3) if lo <= x <= hi else None


def _id(v):
    v = str(v or '').strip()
    return v if re.fullmatch(r'[a-z0-9]{6,16}', v) else uuid.uuid4().hex[:10]


def _geo(v):
    if not isinstance(v, dict):
        return None
    try:
        lat, lon = float(v.get('lat')), float(v.get('lon'))
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return {'name': _clean(v.get('name'), 200), 'lat': round(lat, 6), 'lon': round(lon, 6), 'area': _clean(v.get('area'), 80),
            'kind': _clean(v.get('kind'), 12)}


def clean_stops(v):
    """The drops before the last one: [{id, name, geo, km}] — km = road km from the start (None when not known)."""
    if v in (None, ''):
        return []
    if not isinstance(v, list) or len(v) > MAX_STOPS:
        raise ValueError('A trip has at most %d extra drops' % MAX_STOPS)
    out, seen = [], set()
    for x in v:
        if not isinstance(x, dict):
            raise ValueError('Invalid drop')
        name = _clean(x.get('name'), 200)
        if not name:
            continue                     # a drop added and left empty is not a drop
        sid = _id(x.get('id'))
        while sid in seen:
            sid = uuid.uuid4().hex[:10]
        seen.add(sid)
        out.append({'id': sid, 'name': name, 'geo': _geo(x.get('geo')), 'km': _num(x.get('km'), 0, 20000)})
    return out


def clean_jobs(v, stops=()):
    """What the lorry carries for whom. A job's drop is one of the stops, or '' for the trip's last drop ("To")."""
    if v in (None, ''):
        return []
    if not isinstance(v, list) or len(v) > MAX_JOBS:
        raise ValueError('A trip has at most %d jobs' % MAX_JOBS)
    ids = {s['id'] for s in stops}
    out, seen = [], set()
    for x in v:
        if not isinstance(x, dict):
            raise ValueError('Invalid job')
        jid = _id(x.get('id'))
        while jid in seen:
            jid = uuid.uuid4().hex[:10]
        seen.add(jid)
        drop = str(x.get('drop') or '')
        job = {'id': jid, 'project': _clean(x.get('project'), 60), 'wo': _clean(x.get('wo'), 40), 'doNo': _clean(x.get('doNo'), 80),
               'customer': _clean(x.get('customer'), 120), 'cargo': _clean(x.get('cargo'), 300),
               'weightKg': _num(x.get('weightKg'), 0, 1e6), 'cbm': _num(x.get('cbm'), 0, 1e5),
               'lengthFt': _num(x.get('lengthFt'), 0, 200), 'pieces': _num(x.get('pieces'), 0, 100000), 'dims': _clean(x.get('dims'), 80),
               'drop': drop if drop in ids else '', 'share': _num(x.get('share'), 0, 100)}
        if not (job['project'] or job['wo'] or job['doNo'] or job['cargo'] or job['customer'] or job['weightKg'] or job['cbm']
                or job['lengthFt'] or job['pieces'] or job['dims']):
            continue                     # a row added and left empty is not a job
        out.append(job)
    return out


def _r1(x):
    """one decimal, halves up — the same as Math.round in bm_jobs.js"""
    return math.floor(x * 10 + 0.5) / 10


def _r2(x):
    return math.floor(x * 100 + 0.5) / 100


def clean_split(v):
    return v if v in BASES else 'auto'


def _dist(job, stops, total_km):
    if job.get('drop'):
        s = next((s for s in stops if s['id'] == job['drop']), None)
        return s.get('km') if s else None
    return total_km


def basis_for(jobs, stops, basis='auto', total_km=None):
    """(the basis used, why) — 'auto' chooses; a chosen basis falls back when its figures are missing."""
    if basis == 'manual':
        return 'manual', ''
    have_w = all((j.get('weightKg') or 0) > 0 for j in jobs)
    have_v = all((j.get('cbm') or 0) > 0 for j in jobs)
    have_f = all((j.get('lengthFt') or 0) > 0 for j in jobs)
    dists = [_dist(j, stops, total_km) for j in jobs]
    have_d = all(d is not None and d > 0 for d in dists)
    one_drop = len({j.get('drop') or '' for j in jobs}) <= 1
    if basis == 'auto':
        if one_drop:
            return (('weight', 'one drop for all') if have_w else ('cbm', 'weights missing') if have_v else
                    ('ft', 'weights and m³ missing') if have_f else ('equal', 'no weights, m³ or lengths'))
        if have_w and have_d:
            return 'tkm', 'different drops'
        return ('km', 'weights missing') if have_d else ('weight', 'distances missing') if have_w else ('equal', 'no weights or distances')
    need = {'weight': have_w, 'ft': have_f, 'cbm': have_v, 'tkm': have_w and have_d, 'km': have_d, 'equal': True}
    if need.get(basis):
        return basis, ''
    return basis_for(jobs, stops, 'auto', total_km)[0], 'figures missing for ' + BASIS_LABEL.get(basis, basis)


def shares(jobs, stops=(), basis='auto', total_km=None):
    """{'basis', 'label', 'why', 'ok', 'shares': {job id: % (1 decimal, adding up to 100.0)}}."""
    jobs = list(jobs or [])
    if not jobs:
        return {'basis': '', 'label': '', 'why': '', 'ok': True, 'shares': {}}
    if len(jobs) == 1:
        return {'basis': 'equal', 'label': 'one job', 'why': '', 'ok': True, 'shares': {jobs[0]['id']: 100.0}}
    used, why = basis_for(jobs, stops, basis, total_km)
    if used == 'manual':
        raw = [j.get('share') or 0 for j in jobs]
        ok = abs(sum(raw) - 100) <= 0.05
    else:
        def w(j):
            kg, cbm, d = j.get('weightKg') or 0, j.get('cbm') or 0, _dist(j, stops, total_km) or 0
            return {'weight': kg, 'ft': j.get('lengthFt') or 0, 'cbm': cbm, 'tkm': kg / 1000 * d, 'km': d, 'equal': 1}[used]
        raw = [w(j) for j in jobs]
        ok = sum(raw) > 0
        if not ok:
            raw, used, why = [1] * len(jobs), 'equal', 'nothing to weigh by'
            ok = True
    tot = sum(raw) or 1
    pct = [_r1(x / tot * 100) for x in raw]
    if ok and used != 'manual':
        i = pct.index(max(pct))
        pct[i] = _r1(pct[i] + _r1(100 - sum(pct)))                  # the rounding goes to the biggest share
    return {'basis': used, 'label': BASIS_LABEL.get(used, used), 'why': why, 'ok': ok,
            'shares': {j['id']: _r1(p) for j, p in zip(jobs, pct)}}


def split_amount(amount, sh, jobs=(), lines=None):
    """An amount in RM shared by the % (cents; the rounding to the biggest share). lines: [{amount, drop}] — a charge of
    one drop goes to the jobs unloaded there (by their own % among themselves)."""
    out = {k: 0.0 for k in sh}

    def give(amt, keys):
        ks = [k for k in keys if k in sh]
        tot = sum(sh[k] for k in ks)
        if not ks or amt is None:
            return
        parts = {k: _r2(amt * (sh[k] / tot if tot else 1 / len(ks))) for k in ks}
        big = max(ks, key=lambda k: parts[k])
        parts[big] = _r2(parts[big] + amt - sum(parts.values()))
        for k, v in parts.items():
            out[k] = _r2(out[k] + v)
    if lines:
        for ln in lines:
            drop = ln.get('drop')
            keys = [j['id'] for j in jobs if (j.get('drop') or '') == drop] if drop is not None else list(sh)
            give(_num(ln.get('amount'), -1e9, 1e9), keys or list(sh))
    else:
        give(amount, list(sh))
    return out


def projects(jobs, fallback=''):
    seen = []
    for j in jobs or []:
        p = j.get('project')
        if p and p not in seen:
            seen.append(p)
    if not seen and fallback:
        seen.append(fallback)
    return seen


def summary(jobs, stops, basis, total_km=None):
    """For a list row, a report and the AI: the jobs with their share and drop."""
    if not jobs:
        return None
    sh = shares(jobs, stops, basis, total_km)
    names = {s['id']: s['name'] for s in stops}
    return {'count': len(jobs), 'drops': len(stops) + 1, 'basis': sh['basis'], 'label': sh['label'], 'ok': sh['ok'],
            'jobs': [{'id': j['id'], 'project': j.get('project') or '', 'wo': j.get('wo') or '', 'doNo': j.get('doNo') or '',
                      'customer': j.get('customer') or '', 'cargo': j.get('cargo') or '', 'weightKg': j.get('weightKg'),
                      'lengthFt': j.get('lengthFt'), 'cbm': j.get('cbm'), 'pieces': j.get('pieces'), 'dims': j.get('dims') or '', 'drop': names.get(j.get('drop') or '', ''), 'share': sh['shares'].get(j['id'])}
                     for j in jobs]}


def _n(x):
    """a number as the browser writes it: 20 → '20', 20.5 → '20.5'"""
    return ('%.3f' % x).rstrip('0').rstrip('.')


def size(j):
    """A job's size in one line (the same as BMJobs.size): "4.5 t · 20 ft deck · 18 m³ · 3 pcs · biggest 6.0 × 2.4 × 2.8 m"."""
    if not j:
        return ''
    kg, ft, m3, pc, dims = j.get('weightKg'), j.get('lengthFt'), j.get('cbm'), j.get('pieces'), str(j.get('dims') or '').strip()
    parts = [_n(round(kg) / 1000) + ' t' if kg else '', _n(ft) + ' ft deck' if ft else '', _n(m3) + ' m³' if m3 else '',
             (_n(pc) + (' pc' if pc == 1 else ' pcs')) if pc else '',
             ('biggest ' + dims + ('' if re.search(r'm\s*$', dims, re.I) else ' m')) if dims else '']
    return ' · '.join(p for p in parts if p)

