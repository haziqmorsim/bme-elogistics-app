"""1C39 · Sea distance along the usual shipping lanes, and which land a place is on.

A ship does not sail a straight line: Port Klang → Kuching goes down the Strait of Malacca, through the Singapore
Strait and across the South China Sea. The lanes below are a network of waypoints (lon, lat) on open water; a port
joins the network at its nearest waypoints that a straight line reaches without crossing land. The shortest way
through the network gives the sea kilometres and the line drawn on the map.

landmass(lat, lon) says which piece of land a place is on (Natural Earth 1:10m land, backend/data/landmass.json):
two places on the same land are joined by road, otherwise a sea leg is needed.
"""
import heapq
import json
import math
import threading
from pathlib import Path

DATA = Path(__file__).resolve().parent / 'data'
_lock = threading.Lock()
_land = None
_ports = None
_graph = None


def km(a, b):
    """Great-circle km between (lat, lon) points."""
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(min(1.0, math.sqrt(h)))


# ── land ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _decode(arr):
    pts, x, y = [], 0, 0
    for i in range(0, len(arr), 2):
        if i == 0:
            x, y = arr[0], arr[1]
        else:
            x += arr[i]
            y += arr[i + 1]
        pts.append((x / 1000.0, y / 1000.0))
    return pts


_grid = {}


def _load_land():
    """Land pieces, with a 1° grid index so a point is tested against a few pieces only."""
    global _land
    with _lock:
        if _land is None:
            raw = json.load(open(DATA / 'landmass.json', encoding='utf-8'))['masses']
            land = [(tuple(m['bbox']), _decode(m['pts']), m['area']) for m in raw]
            for i, (bb, _p, _a) in enumerate(land):
                for gx in range(int(math.floor(bb[0])), int(math.floor(bb[2])) + 1):
                    for gy in range(int(math.floor(bb[1])), int(math.floor(bb[3])) + 1):
                        _grid.setdefault((gx, gy), []).append(i)
            _land = land
    return _land


def _inside(pts, x, y):
    c = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi:
            c = not c
        j = i
    return c


# pieces of land joined to another by a bridge or causeway count as that land
_JOINED = [((1.35, 103.82), (3.1, 101.6)),      # Singapore → Peninsula (Causeway, Second Link)
           ((5.41, 100.31), (3.1, 101.6)),      # Penang Island → Peninsula (Penang bridges)
           ((33.0, 131.0), (36.0, 138.0)),      # Kyushu → Honshu (Kanmon bridge and tunnel)
           ((33.8, 133.5), (36.0, 138.0)),      # Shikoku → Honshu (Seto Ohashi and the other bridges)
           ((24.49, 118.13), (30.0, 110.0))]    # Xiamen Island → mainland China (bridges and the causeway)


def _mass_at(lat, lon, min_area=0.0):
    land = _load_land()
    lon = (lon + 180) % 360 - 180
    for i in _grid.get((int(math.floor(lon)), int(math.floor(lat))), ()):
        bb, pts, a = land[i]
        if a >= min_area and bb[0] <= lon <= bb[2] and bb[1] <= lat <= bb[3] and _inside(pts, lon, lat):
            return i
    return None


def _seg_km(lat, lon, a, b):
    """km from (lat, lon) to the coast segment a–b ((lon, lat) points), on a local flat map (fine within ~20 km)."""
    kx, ky = 111.32 * math.cos(math.radians(lat)), 110.57
    ax, ay = (a[0] - lon) * kx, (a[1] - lat) * ky
    bx, by = (b[0] - lon) * kx, (b[1] - lat) * ky
    dx, dy = bx - ax, by - ay
    ll = dx * dx + dy * dy
    t = 0.0 if ll == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / ll))
    return math.hypot(ax + t * dx, ay + t * dy)


def _port_land(lat, lon):
    """A port whose berth the coarse coastline leaves in the water next to a small island says where its land is."""
    for q in ports():
        if q.get('landAt') and km((lat, lon), (q['lat'], q['lon'])) < 2.5:
            return tuple(q['landAt'])
    return None


def landmass(lat, lon, near_km=12):
    """Index of the land a place is on (a place on the shore, a pier, a river mouth: the land whose coast is nearest,
    within near_km). None in open water."""
    i = _mass_at(lat, lon)
    if i is None:
        hint = _port_land(lat, lon)
        if hint:
            return landmass(*hint, near_km=near_km)
        best, bi = near_km, None
        land = _load_land()
        near = set()
        for gx in (-1, 0, 1):
            for gy in (-1, 0, 1):
                near.update(_grid.get((int(math.floor(lon)) + gx, int(math.floor(lat)) + gy), ()))
        box = near_km / 100.0 + 0.05
        for j in near:
            bb, pts, _a = land[j]
            if not (bb[0] - 0.2 <= lon <= bb[2] + 0.2 and bb[1] - 0.2 <= lat <= bb[3] + 0.2):
                continue
            n = len(pts)
            for k in range(n):
                x, y = pts[k]
                x2, y2 = pts[(k + 1) % n]
                if (abs(x - lon) > box and abs(x2 - lon) > box) or (abs(y - lat) > box and abs(y2 - lat) > box):
                    continue
                d = _seg_km(lat, lon, (x, y), (x2, y2))
                if d < best:
                    best, bi = d, j
        i = bi
    for (a, b) in _JOINED:
        if i is not None and i == _mass_at(*a):
            return _mass_at(*b)
    return i


def on_land(lat, lon, min_area=0.0):
    return _mass_at(lat, lon, min_area) is not None


def crosses_land(a, b, skip_km=6.0, step_km=3.0, min_area=0.0):
    """Does the straight line a → b ((lat, lon)) go over land (apart from the first / last skip_km)? Pieces of land
    smaller than min_area (square degrees) are not counted."""
    d = km(a, b)
    n = max(2, int(d / max(step_km, d / 600)))
    dlon = (b[1] - a[1] + 540) % 360 - 180        # the short way round (across 180° in the Pacific)
    for k in range(1, n):
        t = k / n
        if d * t < skip_km or d * (1 - t) < skip_km:
            continue
        lat = a[0] + (b[0] - a[0]) * t
        lon = a[1] + dlon * t
        if on_land(lat, lon, min_area):
            return True
    return False


# ── the lanes ────────────────────────────────────────────────────────────────────────────────────────────────────
# waypoint: (lon, lat). Lanes are chains of waypoint names; neighbours in a chain are joined.
W = {
    'JDF_M': (-124.0, 48.3),
    'MADEIRA_W': (-18.5, 32.0),
    'CAPE_VERDE_W': (-26.0, 15.0),
    'CARATASCA_N': (-84.0, 16.3),
    'GALERA_W': (-80.6, 1.0),
    'SANTA_ELENA_W': (-81.2, -2.3),
    'MAGDALENA_W': (-112.6, 24.3),
    'EUGENIA_W': (-115.6, 27.6),
    'AZUERO_S': (-80.5, 6.9),
    'REYES_W': (-123.4, 38.0),
    'PUGET': (-122.45, 47.9),
    'NORTHLAND_E': (174.7, -35.2),
    'BYRON_E': (154.0, -28.6),
    'ALBANY_S': (118.0, -35.6),
    'NATURALISTE_W': (114.6, -33.4),
    'MARMARA_W': (27.2, 40.6),
    'CANAKKALE': (26.38, 40.14),
    'HEL_E': (19.0, 54.7),
    'ORESUND_S': (12.75, 55.35),
    'ORESUND_N': (12.66, 56.07),
    'JAMMER': (9.3, 57.75),
    'GOS_N': (32.68, 29.55),
    'GOS_M': (33.2, 28.45),
    'MINDANAO_SEA': (123.75, 9.0),
    'SAGAMI': (139.65, 34.85),
    'SHIONO_S': (135.6, 33.2),
    'KYUSHU_S': (130.3, 30.9),
    # Strait of Malacca and Singapore Strait
    'ANDAMAN': (94.9, 6.3), 'MAL_N': (97.6, 6.0), 'MAL_1': (99.5, 4.9), 'MAL_2': (100.55, 3.55), 'MAL_3': (101.05, 2.85),
    'MAL_4': (101.85, 2.05), 'MAL_5': (102.75, 1.55), 'SS_W': (103.45, 1.12), 'SS_M': (103.85, 1.17), 'SS_E': (104.35, 1.27),
    'HORSBURGH': (104.55, 1.45), 'BELAWAN': (98.85, 3.95), 'KLANG_W': (101.18, 2.82), 'RACHADO': (101.72, 2.27),
    # east coast of the Peninsula, Gulf of Thailand
    'EC_1': (104.75, 2.6), 'EC_2': (103.75, 3.95), 'EC_3': (103.7, 4.45), 'EC_4': (103.6, 5.65), 'GT_1': (102.9, 7.2),
    'GT_2': (101.4, 10.5), 'GT_3': (100.75, 12.75), 'GT_4': (100.6, 13.4),
    # South China Sea, Vietnam, China, Korea, Japan
    'SCS_1': (106.2, 4.6), 'CAMAU': (105.4, 7.9), 'VT': (107.3, 10.15), 'VN_A': (108.9, 10.35), 'VN_B': (109.55, 11.5),
    'VN_1': (109.7, 12.4), 'VN_2': (109.45, 15.4), 'DANANG': (108.4, 16.25), 'TONKIN': (107.6, 19.2), 'HAIPHONG': (107.0, 20.55),
    'SCS_2': (110.0, 9.5), 'SCS_3': (112.5, 13.5), 'SCS_4': (114.0, 18.0), 'HK': (114.3, 22.05), 'TW_S': (118.5, 23.2),
    'TW_N': (120.6, 25.6), 'ECS_1': (122.5, 28.6), 'SHANGHAI': (122.4, 30.7), 'ECS_2': (123.7, 32.3), 'YS_1': (123.2, 35.2),
    'SHANDONG_E': (123.0, 37.4), 'BOHAI': (121.2, 38.25), 'TIANJIN': (118.2, 38.85), 'QINGDAO': (120.7, 35.85),
    'BASHI': (121.6, 21.3), 'TAIWAN_E': (122.4, 23.6), 'JEJU_S': (126.6, 32.85), 'KOREA_S': (128.9, 34.7), 'KYUSHU_W': (129.5, 32.6), 'LUZON_S': (121.0, 20.7), 'JP_S1': (126.5, 26.5),
    'JP_S2': (131.5, 31.0), 'JP_S3': (136.0, 33.3), 'KII': (134.85, 33.85), 'KII_N': (135.02, 34.22), 'OSAKA_B': (135.22, 34.5),
    'ISE_S': (137.05, 34.35), 'ISE': (136.78, 34.75), 'IZU_S': (138.9, 34.45), 'URAGA': (139.75, 35.2), 'BOSO_S': (140.0, 34.75),
    'JP_E': (141.5, 35.2),
    # Borneo and the Philippines
    'NATUNA_W': (106.0, 1.6), 'BW_1': (108.0, 1.9), 'DATU': (109.75, 2.3), 'KCH_A': (110.45, 1.78), 'RAJANG': (111.2, 2.65),
    'MUKAH': (112.1, 3.2), 'BINTULU': (113.0, 3.38), 'MIRI': (113.85, 4.6), 'BRUNEI_B': (114.85, 5.25), 'KK': (115.95, 6.1),
    'KUDAT_W': (116.4, 7.25), 'BALABAC': (117.25, 7.6), 'BANGGI_E': (117.6, 7.25), 'SANDAKAN': (118.35, 6.0), 'SULU_E': (119.6, 5.7),
    'DENT': (119.35, 4.75), 'LAHAD_D': (118.55, 4.85), 'TAWAU_A': (118.2, 4.12), 'MANGKALIHAT': (119.4, 1.0), 'SULU_1': (120.5, 8.5),
    'NEGROS_S': (122.9, 8.75), 'BOHOL_W': (123.7, 9.6), 'CEBU_A': (123.8, 10.0), 'MINDORO_W': (120.2, 12.3), 'LUBANG_W': (119.9, 13.9),
    'PALAWAN_W': (117.5, 10.5), 'MANILA_A': (120.55, 14.4), 'CELEBES': (121.5, 4.5), 'MINDANAO_S': (125.9, 5.25),
    'DAVAO_GULF': (125.85, 6.2), 'DAVAO_A': (125.68, 6.95),
    # Indonesia
    'BINTAN_E': (104.85, 0.95), 'RIAU_1': (105.05, 0.3), 'RIAU_2': (105.6, -1.0), 'GASPAR': (106.95, -2.65), 'JAVA_W': (106.95, -5.45),
    'JAKARTA': (106.88, -5.98), 'BANTEN_N': (106.2, -5.75), 'SUNDA': (105.8, -5.85), 'SUNDA_S': (104.8, -6.9), 'JAVA_1': (110.4, -5.75),
    'JAVA_2': (112.6, -6.75), 'SURABAYA': (112.72, -6.95), 'MADURA_N': (113.6, -6.55), 'BALI_SEA': (115.0, -7.5),
    'BALI_N': (115.8, -8.15), 'LOMBOK': (115.72, -8.9), 'MAKASSAR_S': (118.6, -5.4), 'MAKASSAR': (119.3, -5.1), 'MAK_STR': (118.3, -1.5),
    'KALBAR_W': (108.3, 0.6), 'KARIMATA': (108.6, -1.5),
    # Durian Strait → Berhala Strait → Bangka Strait: the short way from the Strait of Malacca to Jakarta and the Java Sea
    'DURIAN_N': (103.6, 0.95), 'DURIAN': (103.66, 0.72), 'DURIAN_S': (103.82, 0.45), 'BERHALA_N': (104.1, -0.15),
    'BERHALA_S': (104.05, -0.75), 'JAMBI_E': (104.65, -1.25), 'BANGKA_N': (104.94, -1.75), 'BANGKA_1': (105.1, -2.15),
    'BANGKA_2': (105.45, -2.27), 'BANGKA_3': (105.68, -2.28), 'BANGKA_4': (105.76, -2.55), 'BANGKA_5': (105.88, -2.78),
    'BANGKA_6': (106.02, -2.9), 'BANGKA_S': (106.12, -3.15), 'BANGKA_SE': (106.35, -3.45),
    # Indian Ocean, Middle East, Europe
    'NINE_DEG': (73.0, 9.0), 'EIGHT_DEG': (73.2, 7.6),
    'TEN_DEG': (92.6, 10.0), 'BOB_1': (88.5, 17.5), 'CHITTAGONG': (91.6, 22.0), 'HOOGHLY': (88.1, 21.4), 'YANGON': (96.25, 16.2),
    'SL_E': (82.2, 7.0), 'SL_SE': (81.9, 5.85), 'SL_S': (80.6, 5.6), 'SL_SW': (80.0, 5.85), 'COLOMBO': (79.7, 6.9), 'CHENNAI': (80.6, 13.1),
    'VIZAG': (83.7, 17.4), 'IN_SW': (76.0, 8.0), 'IN_W': (72.6, 15.0), 'MUMBAI': (72.75, 18.85), 'DIU': (70.5, 20.2),
    'KATHIAWAR_W': (68.7, 21.6), 'KARACHI': (66.8, 24.6), 'AS_1': (62.0, 14.0), 'OMAN_E': (60.0, 22.6), 'HORMUZ': (56.5, 26.6),
    'GULF_E': (55.6, 26.2), 'GULF_1': (54.6, 25.6), 'GULF_2': (51.6, 26.9), 'DAMMAM': (50.4, 26.6), 'ADEN': (50.0, 12.7),
    'ADEN_W': (45.0, 12.2), 'BAB': (43.35, 12.55), 'RED_1': (41.3, 15.5), 'RED_2': (38.3, 21.0), 'RED_3': (35.2, 26.3),
    'GOS': (33.85, 27.55), 'SUEZ_S': (32.55, 29.92), 'PORT_SAID': (32.35, 31.4), 'MED_E': (25.0, 34.0), 'CRETE_E': (26.6, 35.2),
    'MED_C': (15.5, 36.0), 'SICILY': (11.6, 37.3), 'MED_W': (5.0, 37.6), 'LIGURIAN': (8.6, 43.6), 'AEGEAN': (25.3, 37.3),
    'DARD_S': (26.15, 40.02), 'DARD_N': (26.66, 40.38), 'MARMARA': (28.3, 40.85), 'GIBRALTAR': (-5.6, 35.95), 'SPARTEL_W': (-6.4, 35.9),
    'IBERIA_SW': (-9.6, 36.9), 'FINISTERRE': (-10.0, 43.4), 'USHANT': (-5.9, 48.7), 'DOVER': (1.5, 51.0), 'NORTH_SEA': (3.6, 52.2),
    'FRISIAN_N': (5.5, 53.75), 'GERMAN_B': (7.5, 54.1), 'ELBE': (8.6, 53.95), 'JUTLAND_W': (7.6, 57.0), 'SKAGEN': (10.9, 58.0),
    'KATTEGAT': (11.6, 56.9), 'ORESUND': (12.75, 55.65), 'BALTIC': (14.5, 55.0), 'HEL_N': (18.0, 55.0), 'GDANSK_A': (18.7, 54.45),
    'IO_1': (60.0, -2.0), 'GUARDAFUI': (52.0, 11.5), 'SOMALIA_E': (48.0, 2.0), 'MOMBASA': (39.9, -4.1), 'DAR': (39.5, -6.8),
    'DELGADO': (41.2, -10.7), 'MOZ_1': (41.5, -16.0), 'MOZ_2': (36.0, -25.0), 'DURBAN': (31.3, -29.9), 'TRANSKEI': (30.4, -31.9),
    'EAST_LONDON': (28.0, -33.6), 'PE_S': (25.8, -34.4), 'AGULHAS': (20.0, -36.0), 'CAPE': (17.9, -34.6), 'ATL_S1': (5.0, -15.0),
    'GUINEA': (2.0, 3.0), 'LAGOS': (3.4, 6.25), 'TEMA': (0.0, 5.45), 'THREE_POINTS': (-2.1, 4.5), 'ABIDJAN': (-4.0, 5.1),
    'PALMAS': (-7.6, 4.2), 'SIERRA': (-13.8, 7.5), 'BISSAU_W': (-17.0, 11.5), 'ATL_W': (-18.0, 15.0), 'SAHARA_W': (-18.0, 22.0),
    'CANARY': (-13.35, 28.0), 'MOROCCO_W': (-9.8, 32.5),
    # Australia, New Zealand
    'SUMBA_S': (119.5, -10.8), 'TIMOR': (125.5, -11.5), 'ARAFURA': (132.0, -10.4), 'TORRES': (142.4, -10.4), 'YORK_NE': (143.6, -11.0),
    'CORAL': (147.8, -15.8), 'FRASER_E': (153.8, -25.0), 'BRISBANE': (153.55, -27.05), 'SMOKY': (153.5, -31.0),
    'NEWCASTLE_E': (152.4, -33.1), 'SYDNEY': (151.45, -33.95), 'GABO': (150.4, -37.6), 'BASS': (146.2, -39.6), 'OTWAY': (143.5, -39.0),
    'PHILLIP': (144.65, -38.4), 'AUS_W': (112.5, -22.0), 'SHARK': (112.8, -27.0), 'FREMANTLE': (115.55, -32.05), 'LEEUWIN': (114.9, -35.0),
    'AUS_S': (125.0, -36.0), 'TASMAN': (165.0, -36.0), 'NORTH_CAPE': (172.8, -33.9), 'HAURAKI': (175.1, -36.4), 'PNG': (147.1, -9.6),
    # Pacific and the Americas
    'NP_1': (165.0, 42.5), 'NP_2': (-170.0, 47.0), 'NP_3': (-140.0, 45.0), 'JDF': (-124.9, 48.5), 'PT_TOWNSEND': (-122.75, 48.2),
    'SEATTLE': (-122.45, 47.65), 'HARO': (-123.15, 48.4), 'GEORGIA': (-123.35, 49.05), 'VANCOUVER': (-123.3, 49.25),
    'BLANCO_W': (-125.0, 42.8), 'MENDO_W': (-124.6, 40.3), 'SF': (-122.75, 37.75), 'SUR_W': (-122.2, 36.2), 'CONCEPTION_S': (-120.5, 34.3),
    'LA': (-118.3, 33.6), 'BAJA_W': (-117.0, 30.5), 'CABO': (-110.0, 22.6), 'PAC_1': (150.0, 20.0), 'HAWAII': (-157.5, 23.0),
    'PAC_2': (-120.0, 12.0), 'MANZANILLO': (-104.4, 18.95), 'MALA': (-79.85, 7.2), 'BALBOA': (-79.55, 8.85), 'COLON': (-79.9, 9.45),
    'BUENAVENTURA': (-77.4, 3.85), 'ECUADOR_W': (-81.2, -1.0), 'GUAYAQUIL': (-80.5, -3.0), 'PERU_N': (-82.0, -5.0), 'PERU_C': (-79.8, -9.0),
    'CALLAO': (-77.3, -12.05), 'SAN_ANTONIO': (-71.75, -33.6), 'CARIB_W': (-83.0, 13.5), 'GRACIAS': (-82.8, 15.3), 'HONDURAS_N': (-86.0, 16.6),
    'CORTES': (-87.9, 15.95), 'YUCATAN': (-86.2, 21.6), 'HOUSTON': (-94.75, 29.3), 'WINDWARD': (-74.0, 20.0), 'BAHAMAS_E': (-73.5, 26.0),
    'SAVANNAH': (-80.75, 31.95), 'HATTERAS': (-75.0, 35.0), 'NY': (-73.85, 40.35), 'SANTOS': (-46.25, -24.1), 'FRIO': (-41.5, -23.5),
    'ABROLHOS': (-37.5, -17.5), 'BRAZIL_E': (-34.5, -7.0),
}
LANES = [
    ['ANDAMAN', 'MAL_N', 'MAL_1', 'MAL_2', 'MAL_3', 'MAL_4', 'MAL_5', 'SS_W', 'SS_M', 'SS_E', 'HORSBURGH'],
    ['MAL_1', 'BELAWAN'], ['MAL_2', 'BELAWAN'], ['MAL_2', 'KLANG_W'], ['MAL_3', 'KLANG_W', 'RACHADO', 'MAL_4'],
    ['HORSBURGH', 'EC_1', 'EC_2', 'EC_3', 'EC_4', 'GT_1', 'GT_2', 'GT_3', 'GT_4'],
    ['GT_1', 'CAMAU'], ['EC_1', 'SCS_1', 'CAMAU'], ['HORSBURGH', 'SCS_1'],
    ['CAMAU', 'VT', 'VN_A', 'VN_B', 'VN_1', 'VN_2', 'DANANG', 'TONKIN', 'HAIPHONG'], ['SCS_1', 'SCS_2', 'SCS_3', 'SCS_4', 'HK'], ['VT', 'SCS_2'],
    ['VN_1', 'SCS_3'], ['HK', 'TW_S', 'TW_N', 'ECS_1', 'SHANGHAI', 'ECS_2', 'YS_1', 'QINGDAO'], ['YS_1', 'SHANDONG_E', 'BOHAI', 'TIANJIN'],
    ['ECS_2', 'JEJU_S', 'KOREA_S'], ['JEJU_S', 'KYUSHU_W', 'KYUSHU_S', 'JP_S2'],
    ['SCS_4', 'LUZON_S', 'JP_S1', 'JP_S2', 'JP_S3', 'SHIONO_S', 'KII', 'KII_N', 'OSAKA_B'], ['JP_S3', 'ISE_S', 'ISE'], ['JP_S3', 'IZU_S', 'URAGA'],
    ['URAGA', 'SAGAMI', 'BOSO_S', 'JP_E'], ['IZU_S', 'BOSO_S'], ['TW_N', 'JP_S1'],
    ['HORSBURGH', 'NATUNA_W', 'BW_1', 'DATU', 'KCH_A'], ['DATU', 'RAJANG', 'MUKAH', 'BINTULU', 'MIRI', 'BRUNEI_B', 'KK', 'KUDAT_W', 'BALABAC'],
    ['BALABAC', 'BANGGI_E', 'SANDAKAN', 'SULU_E', 'DENT', 'LAHAD_D'], ['DENT', 'TAWAU_A'],
    ['DENT', 'CELEBES', 'MINDANAO_S', 'DAVAO_GULF', 'DAVAO_A'],
    ['SCS_2', 'KK'], ['SCS_3', 'PALAWAN_W', 'LUBANG_W', 'MANILA_A'], ['BALABAC', 'SULU_1', 'NEGROS_S', 'MINDANAO_SEA', 'BOHOL_W', 'CEBU_A'],
    ['SULU_1', 'MINDORO_W', 'LUBANG_W'], ['KCH_A', 'RAJANG'],
    ['SS_E', 'HORSBURGH'], ['HORSBURGH', 'BINTAN_E', 'RIAU_1', 'RIAU_2', 'GASPAR', 'JAVA_W', 'JAKARTA'], ['JAVA_W', 'JAVA_1', 'JAVA_2', 'SURABAYA'],
    ['JAVA_2', 'MADURA_N', 'BALI_SEA', 'BALI_N', 'LOMBOK'],
    ['JAVA_1', 'MAKASSAR_S', 'MAKASSAR'], ['MAKASSAR_S', 'MAK_STR'], ['TAWAU_A', 'MANGKALIHAT', 'MAK_STR'],
    ['BW_1', 'KALBAR_W', 'KARIMATA', 'JAVA_1'], ['GASPAR', 'KARIMATA'], ['JAKARTA', 'BANTEN_N', 'SUNDA', 'SUNDA_S'],
    ['MAL_5', 'DURIAN_N'], ['SS_W', 'DURIAN_N', 'DURIAN', 'DURIAN_S', 'BERHALA_N', 'BERHALA_S', 'JAMBI_E', 'BANGKA_N', 'BANGKA_1',
     'BANGKA_2', 'BANGKA_3', 'BANGKA_4', 'BANGKA_5', 'BANGKA_6', 'BANGKA_S', 'BANGKA_SE', 'JAVA_W'], ['BANGKA_SE', 'JAVA_1'],
    ['MAL_N', 'TEN_DEG', 'SL_E', 'SL_SE', 'SL_S', 'SL_SW', 'COLOMBO', 'IN_SW', 'IN_W', 'MUMBAI', 'DIU', 'KATHIAWAR_W', 'KARACHI'],
    ['ANDAMAN', 'SL_E'], ['ANDAMAN', 'TEN_DEG'], ['SL_SW', 'IN_SW'], ['IN_SW', 'NINE_DEG', 'OMAN_E'], ['SL_SW', 'EIGHT_DEG', 'AS_1'],
    ['LUZON_S', 'BASHI', 'TAIWAN_E', 'JP_S1'],
    ['TEN_DEG', 'BOB_1', 'CHITTAGONG'], ['BOB_1', 'HOOGHLY'], ['BOB_1', 'VIZAG', 'CHENNAI', 'SL_E'], ['MAL_N', 'YANGON'], ['TEN_DEG', 'YANGON'],
    ['SL_S', 'AS_1', 'ADEN', 'ADEN_W', 'BAB', 'RED_1', 'RED_2', 'RED_3', 'GOS', 'GOS_M', 'GOS_N', 'SUEZ_S', 'PORT_SAID', 'MED_E', 'MED_C', 'SICILY', 'MED_W',
     'GIBRALTAR', 'SPARTEL_W', 'IBERIA_SW', 'FINISTERRE', 'USHANT', 'DOVER', 'NORTH_SEA', 'FRISIAN_N', 'GERMAN_B', 'ELBE'],
    ['GERMAN_B', 'JUTLAND_W', 'JAMMER', 'SKAGEN', 'KATTEGAT', 'ORESUND_N', 'ORESUND', 'ORESUND_S', 'BALTIC', 'HEL_N', 'HEL_E', 'GDANSK_A'],
    ['IN_W', 'AS_1'], ['AS_1', 'OMAN_E', 'HORMUZ', 'GULF_E', 'GULF_1', 'GULF_2', 'DAMMAM'], ['KARACHI', 'OMAN_E'], ['MED_W', 'LIGURIAN'],
    ['PORT_SAID', 'CRETE_E', 'AEGEAN', 'DARD_S', 'CANAKKALE', 'DARD_N', 'MARMARA_W', 'MARMARA'], ['MED_E', 'CRETE_E'],
    ['SL_S', 'IO_1', 'MOMBASA', 'DAR', 'DELGADO', 'MOZ_1', 'MOZ_2', 'DURBAN', 'TRANSKEI', 'EAST_LONDON', 'PE_S', 'AGULHAS', 'CAPE', 'ATL_S1',
     'GUINEA', 'LAGOS'], ['ADEN', 'GUARDAFUI', 'SOMALIA_E', 'MOMBASA'], ['AS_1', 'GUARDAFUI'],
    ['GUINEA', 'TEMA', 'THREE_POINTS', 'ABIDJAN', 'PALMAS', 'SIERRA', 'BISSAU_W', 'ATL_W', 'SAHARA_W', 'CANARY', 'MOROCCO_W', 'SPARTEL_W'],
    ['CANARY', 'IBERIA_SW'], ['SUNDA_S', 'SL_S'], ['SUNDA_S', 'IO_1'],
    ['LOMBOK', 'AUS_W', 'SHARK', 'FREMANTLE', 'NATURALISTE_W', 'LEEUWIN', 'ALBANY_S', 'AUS_S', 'OTWAY', 'PHILLIP'],
    ['LOMBOK', 'SUMBA_S', 'TIMOR', 'ARAFURA', 'TORRES', 'YORK_NE', 'CORAL', 'FRASER_E', 'BRISBANE', 'BYRON_E', 'SMOKY', 'NEWCASTLE_E', 'SYDNEY',
     'GABO', 'BASS', 'PHILLIP'], ['TORRES', 'PNG'], ['SYDNEY', 'TASMAN', 'NORTH_CAPE', 'NORTHLAND_E', 'HAURAKI'], ['SUNDA_S', 'AUS_W'],
    ['JP_E', 'NP_1', 'NP_2', 'NP_3', 'JDF', 'JDF_M', 'PT_TOWNSEND', 'PUGET', 'SEATTLE'], ['JDF_M', 'HARO', 'GEORGIA', 'VANCOUVER'],
    ['NP_3', 'SF'], ['JDF', 'BLANCO_W', 'MENDO_W', 'REYES_W', 'SF', 'SUR_W', 'CONCEPTION_S', 'LA'],
    ['LUZON_S', 'PAC_1', 'HAWAII', 'PAC_2', 'AZUERO_S', 'MALA', 'BALBOA'], ['HAWAII', 'LA'], ['LA', 'BAJA_W', 'EUGENIA_W', 'MAGDALENA_W', 'CABO', 'MANZANILLO', 'PAC_2'],
    ['BALBOA', 'COLON'], ['MALA', 'BUENAVENTURA'], ['MALA', 'GALERA_W', 'ECUADOR_W', 'SANTA_ELENA_W', 'GUAYAQUIL', 'PERU_N', 'PERU_C', 'CALLAO', 'SAN_ANTONIO'],
    ['BUENAVENTURA', 'GALERA_W'],
    ['COLON', 'CARIB_W', 'GRACIAS', 'CARATASCA_N', 'HONDURAS_N', 'CORTES'], ['HONDURAS_N', 'YUCATAN', 'HOUSTON'],
    ['COLON', 'WINDWARD', 'BAHAMAS_E', 'SAVANNAH', 'HATTERAS', 'NY'], ['NY', 'USHANT'], ['BAHAMAS_E', 'CANARY'],
    ['CAPE', 'SANTOS', 'FRIO', 'ABROLHOS', 'BRAZIL_E', 'CAPE_VERDE_W', 'MADEIRA_W', 'IBERIA_SW'],
]
# the Panama Canal (about 80 km) and the Suez Canal (about 193 km) are sailed, not crossed in a line
CANALS = {('BALBOA', 'COLON'): 80.0, ('SUEZ_S', 'PORT_SAID'): 193.0}


def _edge_km(a, b):
    c = CANALS.get((a, b)) or CANALS.get((b, a))
    if c:
        return c
    return km((W[a][1], W[a][0]), (W[b][1], W[b][0]))


def _load_graph():
    """The lanes, plus the open-water shortcuts between waypoints (data/sea_edges.json, made by
    tools/build_sea_edges.py: the great circle between the two stays clear of land and reefs), so a route is the
    shortest a ship can sail rather than a zig-zag through the waypoints."""
    global _graph
    with _lock:
        if _graph is None:
            g = {k: {} for k in W}
            pairs = [(a, b) for lane in LANES for a, b in zip(lane, lane[1:])]
            try:
                pairs += [(a, b) for a, b in json.load(open(DATA / 'sea_edges.json', encoding='utf-8'))['edges']
                          if a in W and b in W]
            except (OSError, ValueError, KeyError):
                pass
            for a, b in pairs:
                d = _edge_km(a, b)
                g[a][b] = d
                g[b][a] = d
            _graph = g
    return _graph


def ports():
    global _ports
    with _lock:
        if _ports is None:
            _ports = json.load(open(DATA / 'ports.json', encoding='utf-8'))['ports']
    return _ports


def _attach(p, n=4):
    """The nearest waypoints a ship reaches from this point in a straight line over water."""
    cands = sorted(W, key=lambda k: km(p, (W[k][1], W[k][0])))[:12]
    out = []
    for k in cands:
        q = (W[k][1], W[k][0])
        if out and km(p, q) > 3 * out[0][1] + 150:
            break
        if not crosses_land(p, q, skip_km=12.0):
            out.append((k, km(p, q)))
        if len(out) >= n:
            break
    if not out:
        k = cands[0]
        out = [(k, km(p, (W[k][1], W[k][0])) * 1.3)]
    return out


def _densify(line, step_km=300.0):
    """Long legs drawn along their great circle (a straight line on the map would cut across land)."""
    out = [line[0]]
    for a, b in zip(line, line[1:]):
        d = km(a, b)
        if d > step_km * 1.5:
            la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
            A = (math.cos(la1) * math.cos(lo1), math.cos(la1) * math.sin(lo1), math.sin(la1))
            B = (math.cos(la2) * math.cos(lo2), math.cos(la2) * math.sin(lo2), math.sin(la2))
            om = d / 6371.0088
            n = int(d // step_km)
            for i in range(1, n + 1):
                t = i / (n + 1)
                f, g = math.sin((1 - t) * om) / math.sin(om), math.sin(t * om) / math.sin(om)
                x, y, z = (f * A[0] + g * B[0], f * A[1] + g * B[1], f * A[2] + g * B[2])
                out.append([math.degrees(math.atan2(z, math.hypot(x, y))), math.degrees(math.atan2(y, x))])
        out.append(b)
    return out


def _unwrap(line):
    """Longitudes kept continuous across 180° (a Pacific crossing is drawn as one line)."""
    out = []
    for lat, lon in line:
        if out:
            while lon - out[-1][1] > 180:
                lon -= 360
            while lon - out[-1][1] < -180:
                lon += 360
        out.append([round(lat, 4), round(lon, 4)])
    return out


def sea_route(a, b):
    """Sea km between two ports a, b ((lat, lon)) along the lanes, and the line. {'km', 'line', 'via'}."""
    if km(a, b) < 2:
        return {'km': 0.0, 'line': [list(a), list(b)], 'via': []}
    if not crosses_land(a, b, skip_km=12.0) and km(a, b) < 250:
        return {'km': round(km(a, b), 1), 'line': [list(a), list(b)], 'via': []}
    g = _load_graph()
    sa, sb = _attach(a), _attach(b)
    dist, prev = {}, {}
    heap = []
    for k, d in sa:
        if d < dist.get(k, 1e18):
            dist[k] = d
            prev[k] = None
            heapq.heappush(heap, (d, k))
    goal = {k: d for k, d in sb}
    best, best_end = 1e18, None
    while heap:
        d, k = heapq.heappop(heap)
        if d > dist.get(k, 1e18) or d >= best:
            continue
        if k in goal and d + goal[k] < best:
            best, best_end = d + goal[k], k
        for nb, w in g[k].items():
            nd = d + w
            if nd < dist.get(nb, 1e18):
                dist[nb] = nd
                prev[nb] = k
                heapq.heappush(heap, (nd, nb))
    if best_end is None:
        return None
    path = []
    k = best_end
    while k is not None:
        path.append(k)
        k = prev[k]
    path.reverse()
    line = [list(a)] + [[W[k][1], W[k][0]] for k in path] + [list(b)]
    return {'km': round(best, 1), 'line': _unwrap(_densify(line)), 'via': path}


def nearest_ports(p, mass, n=2, limit_km=900):
    """Ports on the same land as p, nearest first: [(port, straight km)]."""
    out = []
    for q in ports():
        if q.get('mass') is None:
            q['mass'] = landmass(q['lat'], q['lon'])
        if q['mass'] != mass:
            continue
        d = km(p, (q['lat'], q['lon']))
        if d <= limit_km:
            out.append((q, d))
    # a main port is preferred over a small one nearby; the company's own hub (Westports — the port of its fee records)
    # over another terminal of the same port
    out.sort(key=lambda x: (x[1] - (40 if x[0].get('main') else 0) - (25 if x[0].get('hub') else 0)))
    return out[:n]
