"""1C93 · Which side of Malaysia a quotation's place is on: the Peninsula ('mainland') or Sabah, Sarawak and Labuan
('borneo'). A shipment from one side to the other is a domestic one — a forwarder's form may still call it "Export
forwarding charges" (its own ocean export desk), and the reader then said Export.

side(text)        'mainland', 'borneo' or '' (not a Malaysian place, or not known)
direction(rec)    'Domestic' when the route (From → To, or port of loading → port of discharge) crosses between the two
                  sides of Malaysia, else ''
places(texts)     1D20: the country (and in Malaysia the state) of each place, so that the lists of Quote Data can put
                  the routes of one country together

What it knows: the Malaysian towns and ports of the place list the browser uses (web/bm_places_data.js, read once), the
states, the ports' UN/LOCODEs (as forwarders write them in a route: "EX <code> TO <code>"), postcodes, and the company's own site."""
import functools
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


@functools.lru_cache(maxsize=1)
def _rows():
    """[(lower-case name, longitude, state or country, in Malaysia)] of the browser's list, the names in brackets apart ([] when it cannot be read)."""
    out = []
    try:
        s = DATA.read_text(encoding='utf-8')
        s = s[s.index('window.BM_PLACES_DATA=') + len('window.BM_PLACES_DATA='):].strip().rstrip(';')
        d = json.loads(re.sub(r'([{,])([A-Za-z_]+):', r'\1"\2":', s))
        states, local = d.get('states') or [], int(d.get('local') or 16)
        for row in d.get('p') or []:
            if not isinstance(row, list) or len(row) < 5 or not isinstance(row[4], int):
                continue
            for n in [row[0]] + (row[5] if len(row) > 5 and isinstance(row[5], list) else []):
                for part in re.split(r'\s*\(\s*|\s*\)\s*', str(n)):
                    k = re.sub(r'\s+', ' ', part.strip().lower())
                    if len(k) >= 4 and k not in _GENERIC and not re.search(r'\d', k):
                        out.append((k, float(row[2]), states[row[4]] if row[4] < len(states) else '', row[4] < local))
    except Exception:      # noqa: BLE001 — the states, codes and postcodes still work
        return []
    return out


def _names():
    """{lower-case town / port name: side} for the Malaysian places of the browser's list ({} when it cannot be read)."""
    global _NAMES
    with _LOCK:
        if _NAMES is None:
            _NAMES = {}
            for name, lon, _, here in _rows():
                if here:
                    _NAMES.setdefault(name, 'borneo' if lon >= 109.0 else 'mainland')
        return _NAMES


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


# ── 1D20 · the country, and in Malaysia the state, of a place as a quotation writes it ──────────────────────────────
_STATE_OF_CODE = {'Selangor': 'PKG PKW PKN WSP NTP KUL', 'Penang': 'PEN', 'Johor': 'PGU TPP', 'Pahang': 'KUA', 'Terengganu': 'KEM', 'Perak': 'LUM',
                  'Negeri Sembilan': 'PDI', 'Melaka': 'MKZ', 'Sarawak': 'BTU MYY SBW KCH', 'Sabah': 'BKI SDK TWU LDU TMG KUD', 'Labuan': 'LBU'}
_STATE_WORDS = {'Penang': 'penang|pulau pinang', 'Melaka': 'melaka|malacca', 'Kuala Lumpur': 'kuala lumpur|kl', 'Negeri Sembilan': r'negeri sembilan|n\.? ?sembilan',
                **{s: s.lower() for s in ('Johor', 'Kedah', 'Kelantan', 'Pahang', 'Perak', 'Perlis', 'Sabah', 'Sarawak', 'Selangor', 'Terengganu', 'Labuan', 'Putrajaya')}}
_POSTCODES = ((1000, 2999, 'Perlis'), (5000, 9999, 'Kedah'), (10000, 14999, 'Penang'), (15000, 18999, 'Kelantan'), (20000, 24999, 'Terengganu'), (25000, 28999, 'Pahang'),
              (30000, 36999, 'Perak'), (39000, 39999, 'Pahang'), (40000, 48999, 'Selangor'), (49000, 49999, 'Pahang'), (50000, 60999, 'Kuala Lumpur'), (62000, 62999, 'Putrajaya'),
              (63000, 68999, 'Selangor'), (69000, 69999, 'Pahang'), (70000, 73999, 'Negeri Sembilan'), (75000, 78999, 'Melaka'), (79000, 86999, 'Johor'), (87000, 87999, 'Labuan'),
              (88000, 91999, 'Sabah'), (93000, 98999, 'Sarawak'))
# the country written after a town, and the ports abroad that are often written without it
_COUNTRIES = """Afghanistan|Albania|Algeria|Angola|Argentina|Armenia|Australia|Austria|Azerbaijan|Bahrain|Bangladesh|Belarus|Belgium|Belize|Benin|Bhutan|Bolivia|Botswana|Brazil|Brunei
Bulgaria|Burkina Faso|Burundi|Cambodia|Cameroon|Canada|Chad|Chile|China|Colombia|Congo|Costa Rica|Croatia|Cuba|Cyprus|Czech Republic|Denmark|Djibouti|Dominican Republic|Ecuador|Egypt|El Salvador
Equatorial Guinea|Eritrea|Estonia|Ethiopia|Fiji|Finland|France|Gabon|Gambia|Georgia|Germany|Ghana|Greece|Guatemala|Guinea|Guyana|Haiti|Honduras|Hong Kong|Hungary|Iceland|India|Indonesia|Iran|Iraq|Ireland|Israel
Italy|Ivory Coast|Jamaica|Japan|Jordan|Kazakhstan|Kenya|Kuwait|Kyrgyzstan|Laos|Latvia|Lebanon|Liberia|Libya|Lithuania|Luxembourg|Macau|Madagascar|Malawi|Maldives|Mali|Malta|Mauritania|Mauritius|Mexico|Moldova
Mongolia|Montenegro|Morocco|Mozambique|Myanmar|Namibia|Nepal|Netherlands|New Caledonia|New Zealand|Nicaragua|Niger|Nigeria|North Korea|Norway|Oman|Pakistan|Panama|Papua New Guinea|Paraguay|Peru|Philippines|Poland
Portugal|Qatar|Romania|Russia|Rwanda|Samoa|Saudi Arabia|Senegal|Serbia|Seychelles|Sierra Leone|Singapore|Slovakia|Slovenia|Solomon Islands|Somalia|South Africa|South Korea|Spain|Sri Lanka|Sudan|Suriname|Sweden
Switzerland|Syria|Taiwan|Tajikistan|Tanzania|Thailand|Timor-Leste|Togo|Tonga|Trinidad and Tobago|Tunisia|Turkey|Turkmenistan|Uganda|Ukraine|United Arab Emirates|United Kingdom|United States|Uruguay|Uzbekistan
Vanuatu|Venezuela|Vietnam|Yemen|Zambia|Zimbabwe""".replace('\n', '|').split('|')
_COUNTRY_ALSO = {'PRC': 'China', 'P R CHINA': 'China', 'KOREA': 'South Korea', 'REPUBLIC OF KOREA': 'South Korea', 'VIET NAM': 'Vietnam', 'UAE': 'United Arab Emirates', 'USA': 'United States', 'U S A': 'United States',
                 'UK': 'United Kingdom', 'ENGLAND': 'United Kingdom', 'HOLLAND': 'Netherlands', 'BURMA': 'Myanmar', 'PNG': 'Papua New Guinea', 'KSA': 'Saudi Arabia', 'COTE D IVOIRE': 'Ivory Coast',
                 'DR CONGO': 'Congo', 'CZECHIA': 'Czech Republic', 'EAST TIMOR': 'Timor-Leste', 'TIMOR LESTE': 'Timor-Leste', 'HONGKONG': 'Hong Kong', 'TURKIYE': 'Turkey', 'LAO': 'Laos'}
_PORTS_ABROAD = {
    'China': 'SHANGHAI|NINGBO|QINGDAO|TIANJIN|XINGANG|SHENZHEN|YANTIAN|SHEKOU|CHIWAN|GUANGZHOU|NANSHA|HUANGPU|XIAMEN|DALIAN|FUZHOU|LIANYUNGANG|NANJING|WUHAN|ZHANGJIAGANG|TAICANG|ZHUHAI|ZHONGSHAN|FOSHAN|SHANTOU|YANTAI|HANGZHOU|SUZHOU|WUXI|CHONGQING|BEIJING|DONGGUAN|JIANGYIN|CHANGSHU|NANTONG',
    'Indonesia': 'BELAWAN|MEDAN|DUMAI|PEKANBARU|PALEMBANG|PONTIANAK|SAMARINDA|BALIKPAPAN|BANJARMASIN|MAKASSAR|SEMARANG|BATAM|JAMBI|BITUNG|TANJUNG PRIOK|SURABAYA|JAKARTA|KUMAI|SAMPIT|BENGKULU|CILEGON|PERAWANG|TARAKAN|KENDARI|SORONG|JAYAPURA|CIKARANG|TANGERANG|BEKASI|GRESIK',
    'South Korea': 'BUSAN|INCHEON|SEOUL|ULSAN|GWANGYANG', 'Japan': 'YOKOHAMA|KOBE|OSAKA|NAGOYA|TOKYO|HAKATA|MOJI|SHIMIZU', 'Taiwan': 'KAOHSIUNG|KEELUNG|TAICHUNG|TAIPEI',
    'Vietnam': 'HO CHI MINH|HOCHIMINH|CAT LAI|HAIPHONG|HAI PHONG|DA NANG|DANANG|HANOI', 'Thailand': 'BANGKOK|LAEM CHABANG|LAT KRABANG|LATKRABANG|SONGKHLA|HAT YAI|HATYAI|SADAO|SURAT THANI|RAYONG',
    'Philippines': 'MANILA|CEBU|DAVAO|CAGAYAN DE ORO|GENERAL SANTOS|SUBIC|BATANGAS|ILOILO', 'Myanmar': 'YANGON|RANGOON|THILAWA', 'Cambodia': 'SIHANOUKVILLE|PHNOM PENH', 'Singapore': 'JURONG|TUAS',
    'India': 'CHENNAI|MUMBAI|NHAVA SHEVA|MUNDRA|KOLKATA|COCHIN|KOCHI|TUTICORIN|VISAKHAPATNAM|HYDERABAD|NEW DELHI|KANDLA|PUNE|BANGALORE', 'Sri Lanka': 'COLOMBO', 'Bangladesh': 'CHITTAGONG|CHATTOGRAM|DHAKA', 'Pakistan': 'KARACHI|PORT QASIM',
    'Papua New Guinea': 'LAE|PORT MORESBY|KIMBE|RABAUL|MADANG', 'Australia': 'MELBOURNE|SYDNEY|BRISBANE|FREMANTLE|ADELAIDE|DARWIN', 'New Zealand': 'AUCKLAND|TAURANGA|LYTTELTON',
    'Germany': 'HAMBURG|BREMERHAVEN|FRANKFURT', 'Netherlands': 'ROTTERDAM|AMSTERDAM', 'Belgium': 'ANTWERP|ANTWERPEN|ZEEBRUGGE', 'Italy': 'GENOA|GENOVA|LA SPEZIA|LIVORNO|VENICE|TRIESTE|MILAN|RAVENNA|NAPLES',
    'France': 'LE HAVRE|FOS SUR MER|MARSEILLE', 'Spain': 'BARCELONA|VALENCIA|ALGECIRAS|BILBAO', 'United Kingdom': 'FELIXSTOWE|SOUTHAMPTON|LONDON GATEWAY', 'Turkey': 'ISTANBUL|MERSIN|IZMIR|AMBARLI', 'Denmark': 'AARHUS|COPENHAGEN',
    'Sweden': 'GOTHENBURG', 'Poland': 'GDANSK|GDYNIA', 'Portugal': 'LEIXOES|LISBON|SINES', 'United Arab Emirates': 'JEBEL ALI|DUBAI|SHARJAH|ABU DHABI', 'Saudi Arabia': 'JEDDAH|DAMMAM|RIYADH',
    'Ghana': 'TEMA|TAKORADI', 'Ivory Coast': 'ABIDJAN|SAN PEDRO', 'Nigeria': 'LAGOS|APAPA|TINCAN|PORT HARCOURT', 'Cameroon': 'DOUALA|KRIBI', 'Gabon': 'LIBREVILLE|OWENDO', 'Congo': 'POINTE NOIRE|MATADI', 'Liberia': 'MONROVIA', 'Sierra Leone': 'FREETOWN',
    'Benin': 'COTONOU', 'Togo': 'LOME', 'Kenya': 'MOMBASA', 'Tanzania': 'DAR ES SALAAM', 'South Africa': 'DURBAN|CAPE TOWN', 'Colombia': 'CARTAGENA|BUENAVENTURA|BARRANQUILLA|SANTA MARTA', 'Ecuador': 'GUAYAQUIL|ESMERALDAS',
    'Honduras': 'PUERTO CORTES', 'Guatemala': 'PUERTO QUETZAL|SANTO TOMAS DE CASTILLA', 'Costa Rica': 'PUERTO LIMON|CALDERA', 'Peru': 'CALLAO', 'Brazil': 'SANTOS|PARANAGUA|BELEM|ITAJAI', 'Mexico': 'MANZANILLO|VERACRUZ|ALTAMIRA', 'Panama': 'BALBOA',
    'United States': 'LOS ANGELES|LONG BEACH|HOUSTON|NEW YORK|SAVANNAH|NEW ORLEANS|MIAMI', 'Solomon Islands': 'HONIARA', 'Fiji': 'SUVA|LAUTOKA'}
_SHORT = ((r'P(?:OR)?T\.? KLANG', 'PORT KLANG'), (r'JB', 'JOHOR BAHRU'), (r'KL', 'KUALA LUMPUR'), (r'KK', 'KOTA KINABALU'), (r'PJ', 'PETALING JAYA'), (r'S(?:G|UNGEI)', 'SUNGAI'),
          (r'(?:TG|TJG|TANJONG)', 'TANJUNG'), (r'BKT', 'BUKIT'), (r'KG', 'KAMPUNG'))


@functools.lru_cache(maxsize=1)
def _known():
    """(the countries by their names, the longest first; {NAME: (country, state)} of the towns and ports)"""
    words = {c.upper().replace('-', ' '): c for c in _COUNTRIES}
    words.update(_COUNTRY_ALSO)
    towns = {}
    for name, _, area, here in _rows():
        k = re.sub(r'\s+', ' ', re.sub(r'[^A-Z0-9]+', ' ', name.upper())).strip()
        if k and 'BOILERMECH' not in k and area:
            towns.setdefault(k, ('Malaysia', area) if here else ('Thailand' if area == 'Southern Thailand' else area, ''))
    towns.update({n: (c, '') for c, names in _PORTS_ABROAD.items() for n in names.split('|')})
    towns['PORT KLANG'] = ('Malaysia', 'Selangor')
    return sorted(words.items(), key=lambda x: -len(x[0])), towns


@functools.lru_cache(maxsize=6000)
def proper(text):
    """1D21: "JOHOR BAHRU", "johor bahru" and "JB" are written "Johor Bahru" in the records: read from an invoice in capitals, one
    town became a second destination in Insights and in every list. Only towns, ports, states and countries that are known;
    a company, an address and a name in its usual spelling stay as they are."""
    raw = re.sub(r'\s+', ' ', str(text or '')).strip()
    if not raw:
        return raw
    names, towns = _known()
    words = set(towns) | {k for k, _ in names} | {s.upper() for s in _STATE_WORDS} | {'BOILERMECH', 'SUBANG'}
    out = []
    for i, part in enumerate(re.split(r'(\s*,\s*)', raw)):
        if i % 2 == 0 and part and (part.isupper() or part.islower()):
            k = ' ' + re.sub(r'\s+', ' ', re.sub(r'[^A-Z0-9]+', ' ', part.upper())).strip() + ' '
            for a, b in _SHORT:
                k = re.sub(r'(?<= )' + a + r'(?= )', b, k)
            k = k.strip()
            if k in words:
                part = ' '.join(w.capitalize() for w in k.split())
        out.append(part)
    return ''.join(out)


def _state_written(low):
    """The state written in the text, the last one ("Bukit Mertajam, Penang")"""
    last = (-1, '')
    for name, words in _STATE_WORDS.items():
        for m in re.finditer(r'(?<![a-z])(?:' + words + r')(?![a-z])', low):
            last = max(last, (m.start(), name))
    return last[1]


@functools.lru_cache(maxsize=6000)
def where(text):
    """(country, state) of a place as it is written; ('', '') when it is not known. The state for Malaysia only."""
    raw = re.sub(r'\s+', ' ', str(text or '')).strip()
    up = ' ' + re.sub(r'\s+', ' ', re.sub(r'[^A-Z0-9]+', ' ', raw.upper())).strip() + ' '
    if not up.strip():
        return ('', '')
    for a, b in _SHORT:
        up = re.sub(r'(?<= )' + a + r'(?= )', b, up)
    names, towns = _known()
    c = next((v for k, v in names if up.endswith(' ' + k + ' ')), '') or next((v for k, v in names if len(k) > 4 and ' ' + k + ' ' in up), '')
    if c:
        return (c, '')
    st = _state_written(up.lower())
    if st:
        return ('Malaysia', st)
    if re.search(r'^ PT [A-Z]', up):      # an Indonesian company (PT Boilermech is not Boilermech in Subang)
        return ('Indonesia', '')
    parts, best = up.split(), ''
    for n in range(min(5, len(parts)), 0, -1):                  # the longest name first: "Port Moresby" before "Port"
        best = next((k for k in (' '.join(parts[i:i + n]) for i in range(len(parts) - n + 1)) if k in towns), '')
        if best:
            return towns[best]
    code = next((s for s, codes in _STATE_OF_CODE.items() if re.search(r' (?:MY ?)?(?:' + codes.replace(' ', '|') + r') ', up)), '')
    if code:
        return ('Malaysia', code)
    if re.search(r'BOILER ?MECH| SUBANG ', up):                  # the company's own site
        return ('Malaysia', 'Selangor')
    m = re.search(r' (\d{5}) ', up)
    code = next((s for a, b, s in _POSTCODES if m and a <= int(m.group(1)) <= b), '')
    if code or re.search(r' (?:EAST |WEST |PENINSULAR )?MALAYSIA | SEMENANJUNG ', up):
        return ('Malaysia', code)
    return ('', '')


def places(texts):
    """{place as written: [country, state]} for the places that are known, each once"""
    out = {}
    for t in texts:
        t = str(t or '').strip()
        if t and t not in out:
            try:
                c, s = where(t)
            except Exception:      # noqa: BLE001 — a help for the lists only
                c, s = '', ''
            out[t] = [c, s]
    return {t: ([c, s] if s else [c]) for t, (c, s) in out.items() if c}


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
