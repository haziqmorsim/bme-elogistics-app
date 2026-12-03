#!/usr/bin/env python3
"""1C39 · The sea legs of the route survey (web/route_km_data.js) worked out by the system's own sea-lane engine
(backend/sea_lanes.py), so a fee's km in Journey / Insights and the km of a trip or quotation over the same sea come
from one place and say the same.

Road legs (Google Maps between the exact companies) and the air leg are kept as they are.
Run from app/:  python3 -I tools/update_route_sea.py"""
import json
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP / 'backend'))
import sea_lanes  # noqa: E402

PORT = {   # survey place → port in backend/data/ports.json
    'PK': 'Westports (Port Klang)', 'S_BELAWAN': 'Belawan Port (Medan)', 'S_BINTULU': 'Bintulu Port',
    'S_BUENAVENTURA': 'Port of Buenaventura', 'S_DUMAI': 'Dumai Port', 'S_GUAYAQUIL': 'Port of Guayaquil',
    'S_JAKARTA': 'Tanjung Priok (Jakarta)', 'S_KOBE': 'Kobe Port', 'S_KOTAKINABALU': 'Kota Kinabalu Port',
    'S_KUCHING': 'Kuching Port (Senari)', 'S_LAHADDATU': 'Lahad Datu Port', 'S_MIRI': 'Miri Port',
    'S_PUERTOCORTES': 'Puerto Cortes', 'S_SHANGHAI': 'Shanghai (Yangshan)', 'S_SIBU': 'Sibu Port',
    'S_SURABAYA': 'Tanjung Perak (Surabaya)', 'S_TAWAU': 'Tawau Port', 'S_WAKAYAMA': 'Wakayama Port',
}
SRC = 'Sea distance along the shipping lanes (BoilerMech sea-lane engine — the same as trips and quotations)'


def main():
    path = APP / 'web' / 'route_km_data.js'
    text = path.read_text(encoding='utf-8')
    m = re.match(r'(?s)(.*?window\.BM_ROUTE_KM=)(\{.*\})(;?\s*)$', text)
    if not m:
        sys.exit('route_km_data.js: unexpected format')
    data = json.loads(m.group(2))
    ports = {p['name']: p for p in sea_lanes.ports()}
    changed = []
    for key, leg in data['routes'].items():
        if leg.get('mode') != 'sea':
            continue
        a, b = key.split('>')
        if a not in PORT or b not in PORT:
            sys.exit('no port for %s' % key)
        pa, pb = ports[PORT[a]], ports[PORT[b]]
        r = sea_lanes.sea_route((pa['lat'], pa['lon']), (pb['lat'], pb['lon']))
        km = round(r['km'], 1)          # as the engine says it (a trip over the same sea shows the same figure)
        changed.append((key, leg['km'], km))
        leg.update({'km': km, 'src': SRC})
    data['note'] = ('Road: Google Maps driving distance between the exact companies. Sea: along the shipping lanes, '
                    'worked out by the sea-lane engine the trips and quotations use (1C39). Each fee line of a shipment '
                    'carries the distance of its route.')
    data['version'] = '1C39 · 2026-12-03'
    head = m.group(1)
    if 'Sea legs: 1C39' not in head:
        head = head.replace('Do not edit by hand. */', 'Do not edit by hand.\n   Sea legs: 1C39, tools/update_route_sea.py (backend/sea_lanes.py). */', 1)
    path.write_text(head + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + m.group(3), encoding='utf-8')
    for key, old, new in changed:
        print('%-18s %7s → %7s km' % (key, old, new))


if __name__ == '__main__':
    main()
