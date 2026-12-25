"""1C93 · Which side of Malaysia a quotation's place is on: the Peninsula ('mainland') or Sabah, Sarawak and Labuan
('borneo'). A shipment from one side to the other is a domestic one — a forwarder's form may still call it "Export
forwarding charges" (its own ocean export desk), and the reader then said Export.

side(text)        'mainland', 'borneo' or '' (not a Malaysian place, or not known)
direction(rec)    'Domestic' when the route (From → To, or port of loading → port of discharge) crosses between the two
                  sides of Malaysia, else ''

What it knows: the Malaysian towns and ports of the place list the browser uses (web/bm_places_data.js, read once), the
states, the ports' UN/LOCODEs (as forwarders write them in a route: "EX <code> TO <code>"), postcodes, and the company's own site."""
import json
import re
import threading
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / 'web' / 'bm_places_data.js'
_LOCK = threading.Lock()
_NAMES = None

# the ports' UN/LOCODEs without "MY" (and with it)
_PORTS = {'mainland': ('PKG', 'PKW', 'PKN', 'WSP', 'NTP', 'PEN', 'PGU', 'TPP', 'KUA', 'KEM', 'LUM', 'PDI', 'MKZ', 'KUL'),
          'borneo': ('BTU', 'MYY', 'SBW', 'KCH', 'BKI', 'SDK', 'TWU', 'LDU', 'LBU', 'TMG', 'KUD')}
_STATES = {'mainland': ('johor', 'kedah', 'kelantan', 'melaka', 'malacca', 'negeri sembilan', 'pahang', 'perak', 'perlis', 'penang',
                        'pulau pinang', 'selangor', 'terengganu', 'kuala lumpur', 'putrajaya', 'west malaysia', 'peninsular malaysia',
                        'semenanjung'),
           'borneo': ('sabah', 'sarawak', 'labuan', 'east malaysia')}
# town names that are also everyday words (Malay or English) — not taken as a place on their own
_GENERIC = {'kota', 'pekan', 'parit', 'rantau', 'song', 'rasa', 'titi', 'intan', 'teras', 'sega', 'labu', 'matu', 'budu', 'pusa', 'meru',
            'bota', 'juru', 'paka', 'sauk', 'kuang', 'kuah', 'jawi', 'lepai', 'damak', 'derga', 'gunong', 'matang', 'pamol', 'sundar',
            'manong', 'bandau', 'kobang', 'selama', 'tokai', 'rasah', 'pantu'}


def _names():
    """{lower-case town / port name: side} for the Malaysian places of the browser's list ({} when it cannot be read)."""
    global _NAMES
    with _LOCK:
        if _NAMES is not None:
            return _NAMES
        out = {}
        try:
            s = DATA.read_text(encoding='utf-8')
            s = s[s.index('window.BM_PLACES_DATA=') + len('window.BM_PLACES_DATA='):].strip().rstrip(';')
            d = json.loads(re.sub(r'([{,])([A-Za-z_]+):', r'\1"\2":', s))
            local = int(d.get('local') or 16)
            for row in d.get('p') or []:
                if not isinstance(row, list) or len(row) < 5 or not isinstance(row[4], int) or row[4] >= local:
                    continue
                side_ = 'borneo' if float(row[2]) >= 109.0 else 'mainland'
                names = [row[0]] + (row[5] if len(row) > 5 and isinstance(row[5], list) else [])
                for n in names:
                    for part in re.split(r'\s*\(\s*|\s*\)\s*', str(n)):
                        k = re.sub(r'\s+', ' ', part.strip().lower())
                        if len(k) >= 4 and k not in _GENERIC and not re.search(r'\d', k):
                            out.setdefault(k, side_)
        except Exception:      # noqa: BLE001 — the states, codes and postcodes still work
            out = {}
        _NAMES = out
        return out


def side(text):
    t = re.sub(r'\s+', ' ', str(text or '')).strip()
    if not t:
        return ''
    up = t.upper()
    for k, codes in _PORTS.items():
        if re.search(r'(?<![A-Z0-9])(?:MY)?(?:' + '|'.join(codes) + r')(?![A-Z0-9])', up):
            return k
    low = t.lower()
    for k, states in _STATES.items():
        if re.search(r'\b(?:' + '|'.join(states) + r')\b', low):
            return k
    best = ''
    for name, k in _names().items():
        if len(name) > len(best) and name in low and re.search(r'(?<![a-z])' + re.escape(name) + r'(?![a-z])', low):
            best, hit = name, k
    if best:
        return hit
    try:
        import place_canon
        if place_canon.canon(t) in ('BM', 'PK'):      # the company's own site; the port next to it
            return 'mainland'
    except Exception:          # noqa: BLE001
        pass
    m = re.search(r'(?<!\d)(\d{5})(?!\d)', t)
    if m:
        n = int(m.group(1))
        if 87000 <= n <= 91999 or 93000 <= n <= 98999:
            return 'borneo'
        if 1000 <= n <= 86999:
            return 'mainland'
    return ''


def direction(rec):
    """'Domestic' when the route crosses between the Peninsula and Sabah / Sarawak / Labuan, else ''."""
    for a, b in ((rec.get('origin'), rec.get('destination')), (rec.get('pol'), rec.get('pod'))):
        sa, sb = side(a), side(b)
        if sa and sb and sa != sb:
            return 'Domestic'
    return ''


def trade(rec):
    """1D19 · Import, Export or Domestic from the countries of the two ends (From → To, else the ports), for a quotation
    that does not say it; '' when a place is not known or both ends are abroad."""
    import price_scope
    for a, b in ((rec.get('origin'), rec.get('destination')), (rec.get('pol'), rec.get('pod'))):
        ca, cb = price_scope.country(a), price_scope.country(b)
        if ca and cb:
            if ca == cb == 'Malaysia':
                return 'Domestic'
            return 'Import' if cb == 'Malaysia' else 'Export' if ca == 'Malaysia' else ''
    return ''


def fill_direction(got):
    """The reading {record, text: {record}} with the direction filled in where the quotation does not print it."""
    for r in (got.get('record'), (got.get('text') or {}).get('record') if isinstance(got.get('text'), dict) else None):
        if isinstance(r, dict) and not r.get('direction'):
            try:
                way = trade(r)
            except Exception:  # noqa: BLE001 — a help only: the reading stands without it
                way = ''
            if way:
                r['direction'] = way
    return got
