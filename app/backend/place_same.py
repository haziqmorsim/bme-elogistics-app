"""1D45 (asked) · are two places the same one, however each paper writes them: "Kulim, Kedah", "KULIM HI-TECH PARK", "Example Glove Sdn Bhd, 09000 Kulim".

  place(a, b)   (n, km): 3 the same (12 km or less), 2 close by (45 km), 1 one is the state or the country of the other, 0 another place
  who(a, b)     are two names the same company, mill or site
  one_town(a, b)  for comparing prices: one town, not the one beside it

A word that many places share says nothing: "Shanghai, China" and "Ningbo, China", "Busan, South Korea" and "Durban, South Africa", "Sungai Petani" and "Sungai Buloh"
were one route in the price history. The browser has the same rules in web/quote_find.js (tests/python/test_v1d45.py compares them); the towns are its own list, web/bm_places_data.js."""
import functools
import json
import math
import re
import unicodedata
from pathlib import Path

LAW = frozenset('SDN BHD BERHAD SENDIRIAN PTE LTD LIMITED PLT ENTERPRISE TRADING HOLDINGS HOLDING GROUP COMPANY CORPORATION RESOURCES INDUSTRIES INDUSTRY INDUSTRIAL PT CV TBK INC LLC CO M THE AND OF DAN'.split())
TRADE = frozenset('PALM OIL MILL MILLS KILANG SAWIT KELAPA LADANG ESTATE PLANT PLANTATION FACTORY WORKS SITE PROJECT GLOVE GLOVES RUBBER LATEX FOOD FOODS STEEL BIOMASS ENERGY POWER PRODUCTS MANUFACTURING ENGINEERING GLOBAL PRIMA JAYA MAJU UNITED ASIA MALAYSIA INDONESIA EXAMPLE WAREHOUSE YARD PREMISES VENDOR'.split())
# words that many places begin with: "Batu Pahat" and "Batu Gajah" are two towns
LAND = frozenset('BATU BUKIT SUNGAI KUALA KOTA TANJUNG TELUK PARIT PASIR PADANG PULAU SIMPANG KAMPUNG BANDAR TAMAN SERI SRI ALOR AIR LUBUK GUNUNG HULU HILIR UTARA SELATAN TIMUR BARAT BHARU LAMA BESAR KECIL JALAN KAWASAN PERINDUSTRIAN LOT PORT JETTY TERMINAL PELABUHAN WHARF CITY TOWN NORTH SOUTH EAST WEST CENTRAL NEW SAN HO CHI PHASE FASA ZON ZONE FREE HI TECH PARK LADANG'.split())
STATE = {'JOHOR': 0, 'KEDAH': 1, 'KELANTAN': 2, 'MELAKA': 3, 'NEGERI SEMBILAN': 4, 'PAHANG': 5, 'PENANG': 6, 'PERAK': 7, 'PERLIS': 8, 'SABAH': 9, 'SARAWAK': 10, 'SELANGOR': 11, 'TERENGGANU': 12, 'KUALA LUMPUR': 13, 'LABUAN': 14, 'PUTRAJAYA': 15}
_FOLD = [(re.compile(p, re.A), t) for p, t in (
    (r'\bPULAU PINANG\b|\bP PINANG\b', 'PENANG'), (r'\bM[AE]LL?AA?[CK]{1,3}A\b', 'MELAKA'), (r'\bJOHORE\b', 'JOHOR'), (r'\bN SEMBILAN\b|\bNS\b|\bN9\b', 'NEGERI SEMBILAN'),
    (r'\bTANJONG\b|\bTG\b|\bTJ\b', 'TANJUNG'), (r'\bSG (?=[A-Z]{3})', 'SUNGAI '), (r'\bSUNGEI\b', 'SUNGAI'), (r'\bBKT\b', 'BUKIT'), (r'\bKG\b', 'KAMPUNG'), (r'\bTELOK\b|\bTLK\b', 'TELUK'), (r'\bAYER\b', 'AIR'),
    (r'\bKOTA BA(?:HA?)?RU\b|\bKOTA BAHRU\b', 'KOTA BHARU'), (r'\bJOHOR BA(?:HA)?RU\b|\bJOHOR BHARU\b|\bJB\b', 'JOHOR BAHRU'), (r'\bPERAI\b', 'PRAI'), (r'\bALOR STAR\b', 'ALOR SETAR'),
    (r'\bPKG\b|\bPELABUHAN KLANG\b|\bPORT KELANG\b', 'PORT KLANG'), (r'\bBKH\b', 'BUKIT KAYU HITAM'), (r'\bKL\b', 'KUALA LUMPUR'), (r'\bKCH\b', 'KUCHING'), (r'\bBTU\b', 'BINTULU'),
    (r'\bHCMC\b|\bHOCHIMINH\b|\bSAIGON\b', 'HO CHI MINH'), (r'\bKALTIM\b', 'KALIMANTAN TIMUR'), (r'\bSRI\b', 'SERI'), (r'\bULU\b', 'HULU'))]
_TOWN_TOO = re.compile(r'KUALA LUMPUR|MELAKA|PENANG|LABUAN|PUTRAJAYA')
_DATA = Path(__file__).resolve().parent.parent / 'web' / 'bm_places_data.js'


@functools.lru_cache(maxsize=60000)
def norm(v):
    """capitals, no signs, the usual spellings one way"""
    t = ''.join(c for c in unicodedata.normalize('NFD', str('' if v is None else v)) if not '\u0300' <= c <= '\u036f').upper()
    t = re.sub(r'[^A-Z0-9]+', ' ', t).strip()
    for rx, to in _FOLD:
        t = rx.sub(to, t)
    return re.sub(r' +', ' ', t).strip()


@functools.lru_cache(maxsize=1)
def _towns():
    """({name: [(name, lat, lon, state)]}, the states and countries, how many of them are Malaysian, the most words a name has)"""
    by, states, local, longest = {}, [], 16, 1
    try:
        s = _DATA.read_text(encoding='utf-8')
        s = s[s.index('window.BM_PLACES_DATA=') + len('window.BM_PLACES_DATA='):].strip().rstrip(';')
        d = json.loads(re.sub(r'([{,])([A-Za-z_]+):', r'\1"\2":', s))
        states, local = d.get('states') or [], int(d.get('local') or 16)
        lands = {norm(s) for s in states}
        for row in d.get('p') or []:
            for n in [row[0]] + (row[5] if len(row) > 5 and isinstance(row[5], list) else []):
                inner = re.search(r'\(([A-Z][^)]*)\)', str(n))                 # "KLIA (Kuala Lumpur International Airport)" has two names
                for k in [norm(re.sub(r'\(.*\)', '', str(n)))] + ([norm(inner.group(1))] if inner and norm(inner.group(1)) not in lands else []):
                    if len(k) < 4 or k in LAND or k in TRADE:
                        continue
                    by.setdefault(k, []).append((row[0], float(row[1]), float(row[2]), row[4]))
                    longest = max(longest, len(k.split(' ')))
    except Exception:  # noqa: BLE001 — without the list the words decide
        by = {}
    return by, states, local, longest


@functools.lru_cache(maxsize=1)
def _lands():
    return frozenset(norm(s) for s in _towns()[1]) | {'MALAYSIA'}


def _nation(c):
    return re.sub(r'^SOUTHERN ', '', c)


class _Told:
    __slots__ = ('T', 'st', 'state', 'words', 'rest', 'name', 'far', 'land')


@functools.lru_cache(maxsize=60000)
def _told(v):
    """what a text names: the towns T [[(name, lat, lon, state), …], …], the state, the countries, the company's name and the other words"""
    by, states, local, longest = _towns()
    lands = _lands()
    whole = norm(v)
    part = [p for p in (norm(p) for p in re.split(r'[,;\n\u00b7]|\s[-\u2013\u2014]\s', str('' if v is None else v))) if p]

    def firm(p):
        w = p.split(' ')
        return p not in lands and (w[0] in ('PT', 'CV') and len(w) > 1 or any(x in LAW and len(x) > 2 for x in w) or any(x in TRADE for x in w))      # the part "Indonesia" is no company

    def read(p):
        w, out, i = p.split(' '), [], 0
        while i < len(w):
            for n in range(min(longest, len(w) - i), 0, -1):
                k = ' '.join(w[i:i + n])
                if k in by:
                    out.append((k, by[k]))
                    i += n
                    break
            else:
                i += 1
        return out
    st = None
    for p in part:
        for k, n in STATE.items():
            if (' ' + k + ' ') in (' ' + p + ' '):
                st = n
    R = [(p, firm(p), read(p)) for p in part]

    def towns(rows):
        H = [h for r in rows for h in r[2]]
        own = [h for h in H if h[0] not in STATE]
        return [h[1] for h in (own or [h for h in H if _TOWN_TOO.fullmatch(h[0])])]
    T = towns([r for r in R if not r[1]]) or towns(R)
    s0 = [p for p in part if p != 'MALAYSIA']
    state = bool(part) and all(p in STATE for p in s0) and not (bool(s0) and bool(re.fullmatch('KUALA LUMPUR|LABUAN|PUTRAJAYA|MELAKA', s0[0])) or len(s0) > 1)
    if state:
        T = []
    if st is not None:
        T = [[x for x in L if x[3] == st] or L for L in T]
    out = _Told()
    out.T, out.st, out.state = T, st, state

    def own(p):
        return [w for w in p.split(' ') if len(w) > 2 and not w.isdigit() and w not in LAW and w not in LAND and w not in TRADE and w not in STATE]
    out.words = own(whole)
    out.rest = [w for p, f, _ in R if not f and p not in lands for w in own(p)]
    out.name = ' '.join(r[0] for r in R if r[1])
    out.far = [c for c in (norm(s) for s in states[local:]) if len(c) > 3 and (' ' + c + ' ') in (' ' + whole + ' ')]
    out.land = (frozenset(_nation(c) for c in out.far) if out.far else frozenset(('MALAYSIA',)) if st is not None or re.search(r'\bMALAYSIA\b', whole)
                else frozenset('MALAYSIA' if t[3] < local else _nation(norm(states[t[3]])) for L in T for t in L))
    return out


def km(a, b):
    r = math.pi / 180
    h = math.sin((b[1] - a[1]) * r / 2) ** 2 + math.cos(a[1] * r) * math.cos(b[1] * r) * math.sin((b[2] - a[2]) * r / 2) ** 2
    return 12742 * math.asin(math.sqrt(min(1.0, h)))


def _slip(a, b):
    """one letter more, one less, one other, two that changed places — in a word of five letters or more"""
    n, m = len(a), len(b)
    if min(n, m) < 5 or abs(n - m) > 1:
        return False
    i = 0
    while i < n and i < m and a[i] == b[i]:
        i += 1
    if i < 1:
        return False
    return a[i + 1:] == b[i + 1:] or a[i:] == b[i + 1:] or a[i + 1:] == b[i:] or (i + 1 < n and i + 1 < m and a[i] == b[i + 1] and a[i + 1] == b[i] and a[i + 2:] == b[i + 2:])


@functools.lru_cache(maxsize=200000)
def place(a, b):
    """(n, km): 3 the same, 2 close by, 1 one is the state or the country of the other, 0 another place; km None when it cannot be told"""
    x, y = norm(a), norm(b)
    if not x or not y:
        return 0, None
    if x == y:
        return 3, 0.0
    A, B = _told(a), _told(b)
    near = min((km(p, q) for L in A.T for p in L for M in B.T for q in M), default=None)
    if near is not None:
        return (3 if near < 12 else 2 if near < 45 else 0), near
    if A.land and B.land and not A.land & B.land:                          # two countries, also when only one of the towns is in the list
        return 0, 9999.0
    if A.state or B.state:
        s, o = (A.st, B) if A.state else (B.st, A)
        if s is not None and o.st == s and not o.words:                     # "Penang" and "Penang Port"
            return 3, None
        got = {o.st} | {t[3] for L in o.T for t in L}
        if s is None:
            return (1 if any(v is not None and v < 16 for v in got) else 0), None
        return (1 if s in got else 0), None
    if A.far and not [w for w in A.words if not any(w in c.split(' ') for c in A.far)]:
        states = _towns()[1]
        return (1 if any(c in A.far for c in B.far) or any(norm(states[t[3]]) in A.far for L in B.T for t in L) else 0), None
    if A.name and B.name:                                                   # the same company, or two in one town that the list does not have
        s, l = (A.rest, B.rest) if len(A.rest) <= len(B.rest) else (B.rest, A.rest)
        return (3 if who(A.name, B.name) or s and all(any(w == v or _slip(w, v) for v in l) for w in s) else 0), None
    V, W = A.words, B.words
    if not V or not W:
        return 0, None
    s, l, of = (W, V, B) if A.T and not B.T else (V, W, A) if B.T and not A.T else (V, W, A) if len(V) <= len(W) else (W, V, B)
    exact = bool((A.T or B.T) and of.name)
    return (3 if all(any(w == v or not exact and _slip(w, v) for v in l) for w in s) else 0), None


@functools.lru_cache(maxsize=200000)
def one_town(a, b):
    """stricter than place() == 3, for comparing prices: the same town by its name ("Kulim Hi-Tech Park" and "Kulim"), not the town beside it ("Ipoh" and "Lahat")"""
    n, away = place(a, b)
    if n != 3 or not away or away <= 3:
        return n == 3
    A, B = _told(a), _told(b)
    lands = {w for c in A.far + B.far for w in c.split(' ')}
    return bool((set(A.words) & set(B.words)) - lands)


@functools.lru_cache(maxsize=60000)
def who(a, b):
    """the same company, mill or site: every word of the shorter name is in the longer one, and one of them is a name (not only "palm oil mill")"""
    def cut(v):
        t = re.sub(r'\bKILANG (?:KELAPA )?SAWIT\b', 'PALM OIL MILL', norm(v), count=1)
        t = re.sub(r'\bLADANG\b', 'ESTATE', re.sub(r'\bKILANG\b', 'MILL', t, count=1), count=1)
        return [w for w in t.split(' ') if len(w) > 1 and not w.isdigit() and w not in LAW]
    A, B = cut(_told(a).name or a), cut(_told(b).name or b)
    if not A or not B:
        return False
    s, l = (A, B) if len(A) <= len(B) else (B, A)
    by = _towns()[0]
    if not any(len(w) >= 3 and w not in TRADE and w not in LAND and w not in STATE and w not in by for w in s):
        def parts(v):
            return [p for p in (' '.join(cut(x)) for x in re.split(r'[,;\n]', str('' if v is None else v))) if p]
        return ' '.join(A) == ' '.join(B) or any(' ' in p and p in parts(b) for p in parts(a))
    return all(any(w == v or len(w) > 5 and _slip(w, v) for v in l) for w in s)
