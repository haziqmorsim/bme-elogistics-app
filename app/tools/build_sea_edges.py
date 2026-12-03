#!/usr/bin/env python3
"""1C39 · Open-water shortcuts for the sea-lane network → backend/data/sea_edges.json

The lanes in backend/sea_lanes.py are chains of waypoints. Sailing only along the chains zig-zags from waypoint to
waypoint, and the kilometres come out 5–15 % above the published port-to-port distances. A ship sails straight
wherever the water allows, so for every two waypoints the great-circle line between them is tested here:

  · the line and two lines beside it (BUF_KM to the left and right) must stay off land (Natural Earth 1:10m land,
    backend/data/landmass.json — the same land the server uses), apart from the last END_KM at either end, where
    a waypoint sits in a strait or a harbour approach;
  · the line must stay out of the reef areas ships keep away from (NO_GO).

Every line that passes becomes a direct edge. Run from app/:  python3 -I tools/build_sea_edges.py   (all pairs, ~20 min)
After adding waypoints:  python3 -I tools/build_sea_edges.py NEW_1,NEW_2   (only the pairs with a new waypoint, kept with the rest)
Needs numpy and matplotlib (build machine only — the server just reads the JSON)."""
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from matplotlib.path import Path as MPath

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP / 'backend'))
import sea_lanes  # noqa: E402

R = 6371.0088
BUF_KM = 8.0          # clearance either side of the line
END_KM = 14.0         # the clearance is not asked for this close to a waypoint (straits, harbour approaches)
STEP_KM = 2.0
# reef areas ships keep out of, (lon, lat) rings
NO_GO = {
    'Dangerous Ground (Spratly reefs)': [(111.5, 8.2), (112.2, 9.3), (113.0, 10.2), (114.0, 11.7), (114.9, 11.6), (116.3, 9.9),
                                         (116.6, 8.7), (115.4, 7.7), (114.2, 7.0), (113.4, 6.1), (112.6, 6.6), (112.0, 7.5)],
    'Paracel Islands': [(110.9, 15.6), (110.9, 17.3), (113.0, 17.3), (113.0, 15.6)],
    'Great Barrier Reef': [(142.6, -10.6), (144.0, -10.6), (145.6, -13.9), (147.2, -16.5), (150.6, -19.5), (153.0, -22.0),
                           (153.3, -24.0), (152.0, -24.6), (149.0, -21.0), (146.0, -18.0), (144.6, -15.0), (143.4, -12.2)],
}


def unit(lat, lon):
    la, lo = np.radians(lat), np.radians(lon)
    return np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], axis=-1)


def latlon(v):
    v = v / np.linalg.norm(v, axis=-1, keepdims=True)
    return np.degrees(np.arcsin(np.clip(v[..., 2], -1, 1))), np.degrees(np.arctan2(v[..., 1], v[..., 0]))


def great_circle(a, b, step_km, offset_km=0.0):
    """Points along the great circle a → b ((lat, lon)), every step_km, moved offset_km to the left."""
    A, B = unit(*a), unit(*b)
    om = math.acos(max(-1.0, min(1.0, float(A @ B))))
    n = max(2, int(math.ceil(om * R / step_km)) + 1)
    t = np.linspace(0, 1, n)[:, None]
    if om < 1e-9:
        P = np.repeat(A[None, :], n, axis=0)
    else:
        P = (np.sin((1 - t) * om) * A + np.sin(t * om) * B) / math.sin(om)
    if offset_km:
        N = np.cross(A, B)
        N /= np.linalg.norm(N)
        d = offset_km / R
        P = np.cos(d) * P + np.sin(d) * N
    lat, lon = latlon(P)
    dist = (t[:, 0] * om * R)
    return lat, lon, dist, om * R


class Land:
    def __init__(self):
        raw = json.load(open(APP / 'backend' / 'data' / 'landmass.json', encoding='utf-8'))['masses']
        self.polys, self.bb = [], []
        grid = {}
        for i, m in enumerate(raw):
            pts = np.array(sea_lanes._decode(m['pts']))
            self.polys.append(MPath(pts))
            bb = m['bbox']
            self.bb.append(bb)
            for gx in range(int(math.floor(bb[0])), int(math.floor(bb[2])) + 1):
                for gy in range(int(math.floor(bb[1])), int(math.floor(bb[3])) + 1):
                    grid.setdefault((gx, gy), []).append(i)
        self.grid = grid
        self.nogo = [MPath(np.array(r)) for r in NO_GO.values()]

    def hits(self, lat, lon):
        """Any of the points on land?"""
        cells = {}
        gx = np.floor(lon).astype(int)
        gy = np.floor(lat).astype(int)
        for k, (x, y) in enumerate(zip(gx, gy)):
            cells.setdefault((x, y), []).append(k)
        cand = set()
        for c in cells:
            cand.update(self.grid.get(c, ()))
        if not cand:
            return False
        P = np.column_stack([lon, lat])
        for i in cand:
            bb = self.bb[i]
            m = (lon >= bb[0]) & (lon <= bb[2]) & (lat >= bb[1]) & (lat <= bb[3])
            if m.any() and self.polys[i].contains_points(P[m]).any():
                return True
        return False

    def in_no_go(self, lat, lon):
        P = np.column_stack([lon, lat])
        return any(p.contains_points(P).any() for p in self.nogo)


def clear(land, a, b):
    """Can a ship sail the great circle a → b with BUF_KM of water either side?"""
    lat, lon, dist, total = great_circle(a, b, 25.0)                      # quick look first
    inner = (dist > 3) & (dist < total - 3)
    if land.hits(lat[inner], lon[inner]) or land.in_no_go(lat, lon):
        return False
    lat, lon, dist, total = great_circle(a, b, STEP_KM)
    inner = (dist > 1.0) & (dist < total - 1.0)
    if land.hits(lat[inner], lon[inner]):
        return False
    for off in (BUF_KM, -BUF_KM):
        lat, lon, dist, total = great_circle(a, b, STEP_KM, off)
        mid = (dist > END_KM) & (dist < total - END_KM)
        if mid.any() and land.hits(lat[mid], lon[mid]):
            return False
    return True


def main():
    t0 = time.time()
    land = Land()
    names = sorted(sea_lanes.W)
    out = APP / 'backend' / 'data' / 'sea_edges.json'
    only = set(sys.argv[1].split(',')) if len(sys.argv) > 1 else None
    if only:
        unknown = only - set(names)
        if unknown:
            sys.exit('not waypoints: %s' % ', '.join(sorted(unknown)))
    lane = set()
    for chain in sea_lanes.LANES:
        for a, b in zip(chain, chain[1:]):
            lane.add(tuple(sorted((a, b))))
    canal_ends = {n for pair in sea_lanes.CANALS for n in pair}
    edges = []
    if only:
        edges = [e for e in json.load(open(out, encoding='utf-8'))['edges']
                 if e[0] in sea_lanes.W and e[1] in sea_lanes.W and not (set(e) & only)]
    tested = 0
    for i, a in enumerate(names):
        pa = (sea_lanes.W[a][1], sea_lanes.W[a][0])
        for b in names[i + 1:]:
            if (a, b) in lane or (only and a not in only and b not in only):
                continue
            pb = (sea_lanes.W[b][1], sea_lanes.W[b][0])
            d = sea_lanes.km(pa, pb)
            if d < 1 or (a in canal_ends and b in canal_ends):
                continue
            tested += 1
            if clear(land, pa, pb):
                edges.append([a, b])
        if i % 25 == 0:
            print(f'{i}/{len(names)}  edges {len(edges)}  tested {tested}  {time.time() - t0:.0f}s', file=sys.stderr)
    json.dump({'about': 'Open-water shortcuts between sea-lane waypoints (tools/build_sea_edges.py): the great circle '
                        'between the two stays %g km clear of land and out of reef areas.' % BUF_KM,
               'waypoints': len(names), 'edges': edges}, open(out, 'w', encoding='utf-8'), separators=(',', ':'))
    print(f'{len(edges)} shortcuts of {tested} tested → {out}  ({time.time() - t0:.0f}s)')


if __name__ == '__main__':
    main()
