"""Builds web/bm_geo_detail.js (the drawn route map) and backend/data/landmass.json (which land a place is on)
from Natural Earth 1:10m (public domain, naturalearthdata.com).

  python3 -I build_geo.py <natural-earth geojson dir> <web out .js> <backend out .json>

Detail region (Malaysia and its neighbours) is cut into 2° cells so a map draws only the cells it shows; the rest of
the world is a coarse layer for long sea routes. Coordinates are stored as integers (1/1000°), each line delta-coded.
"""
import json, math, sys

src, out_js, out_land = sys.argv[1:4]
R = (92.0, -12.0, 128.0, 24.0)          # lon0, lat0, lon1, lat1 of the detail region
CELL = 2.0
TOL_DETAIL, TOL_WORLD = 0.0035, 0.12


def load(name):
    return json.load(open(src + '/' + name, encoding='utf-8'))['features']


def rings(geom):
    t, c = geom['type'], geom['coordinates']
    if t == 'Polygon':
        return [c[0]] + c[1:]
    if t == 'MultiPolygon':
        return [r for p in c for r in p]
    return []


def lines(geom):
    t, c = geom['type'], geom['coordinates']
    return [c] if t == 'LineString' else c if t == 'MultiLineString' else []


def dp(pts, tol):
    """Douglas–Peucker (iterative)."""
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        ax, ay = pts[a]
        bx, by = pts[b]
        dx, dy = bx - ax, by - ay
        L = dx * dx + dy * dy
        best, bi = -1, -1
        for i in range(a + 1, b):
            px, py = pts[i]
            if L == 0:
                d = (px - ax) ** 2 + (py - ay) ** 2
            else:
                t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
                d = (px - ax - t * dx) ** 2 + (py - ay - t * dy) ** 2
            if d > best:
                best, bi = d, i
        if best > tol * tol:
            keep[bi] = True
            stack += [(a, bi), (bi, b)]
    return [p for p, k in zip(pts, keep) if k]


def clip(poly, x0, y0, x1, y1):
    """Sutherland–Hodgman against a rectangle."""
    def side(pts, inside, cut):
        out = []
        if not pts:
            return out
        prev = pts[-1]
        for cur in pts:
            if inside(cur):
                if not inside(prev):
                    out.append(cut(prev, cur))
                out.append(cur)
            elif inside(prev):
                out.append(cut(prev, cur))
            prev = cur
        return out
    def cx(x):
        return lambda p, q: (x, p[1] + (q[1] - p[1]) * (x - p[0]) / (q[0] - p[0]))
    def cy(y):
        return lambda p, q: (p[0] + (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1]), y)
    pts = [tuple(p[:2]) for p in poly]
    pts = side(pts, lambda p: p[0] >= x0, cx(x0))
    pts = side(pts, lambda p: p[0] <= x1, cx(x1))
    pts = side(pts, lambda p: p[1] >= y0, cy(y0))
    pts = side(pts, lambda p: p[1] <= y1, cy(y1))
    return pts


def enc(pts):
    """[x0, y0, dx, dy, …] in 1/1000°."""
    out, px, py = [], 0, 0
    for i, (x, y) in enumerate(pts):
        ix, iy = round(x * 1000), round(y * 1000)
        if i and ix == px and iy == py:
            continue
        out += [ix - px, iy - py] if i else [ix, iy]
        px, py = ix, iy
    return out


def bbox(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def area(pts):
    return abs(sum(pts[i][0] * pts[i - 1][1] - pts[i - 1][0] * pts[i][1] for i in range(len(pts)))) / 2


land = []
for f in load('ne_10m_land.geojson') + load('ne_10m_minor_islands.geojson'):
    for r in rings(f['geometry']):
        land.append([tuple(p[:2]) for p in r])
print(len(land), 'land rings')

# ── detail cells ──
cells = {}
for ring in land:
    x0, y0, x1, y1 = bbox(ring)
    if x1 < R[0] or x0 > R[2] or y1 < R[1] or y0 > R[3]:
        continue
    simple = dp(ring, TOL_DETAIL)
    if len(simple) < 4 or area(simple) < 0.00002:
        continue
    for cx in range(int(math.floor((max(x0, R[0]) - R[0]) / CELL)), int(math.floor((min(x1, R[2] - 1e-9) - R[0]) / CELL)) + 1):
        for cy in range(int(math.floor((max(y0, R[1]) - R[1]) / CELL)), int(math.floor((min(y1, R[3] - 1e-9) - R[1]) / CELL)) + 1):
            bx0, by0 = R[0] + cx * CELL, R[1] + cy * CELL
            part = clip(simple, bx0, by0, bx0 + CELL, by0 + CELL)
            if len(part) >= 3 and area(part) > 1e-6:
                cells.setdefault('%d,%d' % (cx, cy), []).append(enc(part))
print(len(cells), 'cells')

# ── world layer ──
world = []
for ring in land:
    s = dp(ring, TOL_WORLD)
    if len(s) >= 4 and area(s) > 0.15:
        world.append(enc(s))
print(len(world), 'world rings')


def take_lines(feats, keep, tol):
    out = []
    for f in feats:
        if not keep(f['properties']):
            continue
        for l in lines(f['geometry']):
            pts = [tuple(p[:2]) for p in l]
            if not pts:
                continue
            x0, y0, x1, y1 = bbox(pts)
            if x1 < R[0] or x0 > R[2] or y1 < R[1] or y0 > R[3]:
                continue
            s = dp(pts, tol)
            if len(s) >= 2:
                out.append(s)
    return out


borders = [enc(l) for l in take_lines(load('ne_10m_admin_0_boundary_lines_land.geojson'), lambda p: True, 0.004)]
states = [enc(l) for l in take_lines(load('ne_10m_admin_1_states_provinces_lines.geojson'),
                                     lambda p: (p.get('ADM0_A3') or p.get('adm0_a3')) in ('MYS', 'BRN', 'THA', 'IDN'), 0.004)]
roads_major, roads_other = [], []
for f in load('ne_10m_roads.geojson'):
    p = f['properties']
    for l in lines(f['geometry']):
        pts = [tuple(q[:2]) for q in l]
        if not pts:
            continue
        x0, y0, x1, y1 = bbox(pts)
        if x1 < R[0] or x0 > R[2] or y1 < R[1] or y0 > R[3] or p.get('type') == 'Ferry Route':
            continue
        major = p.get('type') == 'Major Highway' or p.get('expressway') == 1
        if not major and (x1 < 99.0 or x0 > 120.0 or y1 < 0.8 or y0 > 7.6):   # smaller roads: Malaysia, Singapore, Brunei
            continue
        s = enc(dp(pts, 0.003 if major else 0.004))
        (roads_major if major else roads_other).append(s)
labels = []
for f in load('ne_10m_admin_1_states_provinces.geojson'):
    p = f['properties']
    if p.get('adm0_a3') in ('MYS', 'BRN', 'SGP') and p.get('longitude') is not None:
        labels.append([p.get('name'), round(p['longitude'], 3), round(p['latitude'], 3), 's'])
for f in load('ne_10m_admin_0_countries.geojson'):
    p = f['properties']
    if p.get('LABEL_X') is not None and R[0] - 10 < p['LABEL_X'] < R[2] + 10 and R[1] - 10 < p['LABEL_Y'] < R[3] + 10:
        labels.append([p.get('NAME_EN') or p.get('NAME'), round(p['LABEL_X'], 3), round(p['LABEL_Y'], 3), 'c'])
print(len(borders), 'borders', len(states), 'state lines', len(roads_major), '+', len(roads_other), 'roads', len(labels), 'labels')

js = ('/* BoilerMech 1C39 — geography for the route map (generated by tools/build_geo.py; do not edit by hand).\n'
      '   Natural Earth 1:10m, public domain (naturalearthdata.com). Lines: [x0,y0,dx,dy,…] in 1/1000 degree. */\n'
      'window.BM_GEO_DETAIL=' + json.dumps({'v': '1c39', 'region': R, 'cell': CELL, 'cells': cells, 'world': world, 'borders': borders,
                                            'states': states, 'roads': roads_major, 'roads2': roads_other, 'labels': labels},
                                           separators=(',', ':'), ensure_ascii=False) + ';\n')
open(out_js, 'w', encoding='utf-8').write(js)
print(len(js), 'bytes js')

# ── landmass: which land a place is on (server: is there a road between two places?) ──
masses = []
for ring in land:
    s = dp(ring, 0.01)
    a = area(s)
    if len(s) >= 4 and a > 0.002:
        masses.append({'bbox': [round(v, 3) for v in bbox(s)], 'area': round(a, 4), 'pts': enc(s)})
masses.sort(key=lambda m: -m['area'])
json.dump({'note': 'Natural Earth 1:10m land, public domain. pts: [x0,y0,dx,dy,…] in 1/1000 degree.', 'masses': masses},
          open(out_land, 'w', encoding='utf-8'), separators=(',', ':'))
print(len(masses), 'landmasses')
