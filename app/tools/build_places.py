"""Builds web/bm_places_data.js from GeoNames cities1000 (CC BY 4.0, via lutangar/cities.json) and the Malaysian
postcode list (MIT, AsyrafHussin/malaysia-postcodes), plus BoilerMech's logistics places (ports, airports, parks,
border crossings). Run: python3 -I build.py <cities.json dir> <postcodes dir> <out.js>"""
import json, re, sys, math
cdir, pdir, out = sys.argv[1:4]
cities = json.load(open(cdir + '/cities.json', encoding='utf-8'))
a1 = {x['code']: x['name'] for x in json.load(open(cdir + '/admin1.json', encoding='utf-8'))}
MY_STATES = 16          # the first 16 are Malaysian states / territories; after them come countries
STATES = ['Johor', 'Kedah', 'Kelantan', 'Melaka', 'Negeri Sembilan', 'Pahang', 'Penang', 'Perak', 'Perlis', 'Sabah', 'Sarawak',
          'Selangor', 'Terengganu', 'Kuala Lumpur', 'Labuan', 'Putrajaya', 'Singapore', 'Brunei', 'Southern Thailand']
FIX = {'Malacca': 'Melaka', 'Pulau Pinang': 'Penang', 'Wp Kuala Lumpur': 'Kuala Lumpur', 'Wp Labuan': 'Labuan', 'Wp Putrajaya': 'Putrajaya'}
def st(name):
    name = FIX.get(name, name)
    return STATES.index(name) if name in STATES else -1
places = []          # [name, lat, lon, kind, state, aliases, rank]
def add(name, lat, lon, kind, state, aliases=(), rank=0):
    places.append([name, round(float(lat), 4), round(float(lon), 4), kind, state, list(aliases), rank])
    return len(places) - 1
for x in cities:
    c = x['country']
    if c == 'MY':
        add(x['name'], x['lat'], x['lng'], 't', st(a1.get('MY.' + x['admin1'], '')))
    elif c == 'SG':
        add(x['name'], x['lat'], x['lng'], 't', st('Singapore'))
    elif c == 'BN':
        add(x['name'], x['lat'], x['lng'], 't', st('Brunei'))
    elif c == 'TH' and float(x['lat']) < 7.7:
        add(x['name'], x['lat'], x['lng'], 't', st('Southern Thailand'))
idx = {}
for i, p in enumerate(places):
    idx.setdefault(p[0].lower(), []).append(i)
def find(name, state=None):
    for i in idx.get(name.lower(), []):
        if state is None or places[i][4] == st(state):
            return i
    return None
# bigger towns first when several start the same way
MAJOR = ['Kuala Lumpur', 'George Town', 'Ipoh', 'Shah Alam', 'Petaling Jaya', 'Subang Jaya', 'Klang', 'Johor Bahru', 'Malacca', 'Kuching',
         'Kota Kinabalu', 'Seremban', 'Kuantan', 'Kuala Terengganu', 'Kota Bharu', 'Alor Setar', 'Butterworth', 'Sungai Petani', 'Taiping',
         'Miri', 'Sibu', 'Bintulu', 'Sandakan', 'Tawau', 'Putrajaya', 'Cyberjaya', 'Kajang', 'Rawang', 'Pasir Gudang', 'Batu Pahat', 'Muar',
         'Kluang', 'Segamat', 'Kulai', 'Skudai', 'Kangar', 'Teluk Intan', 'Kuala Selangor', 'Banting', 'Sepang', 'Nilai', 'Port Dickson',
         'Temerluh', 'Bentung', 'Lahad Datu', 'Labuan', 'Perai', 'Bayan Lepas', 'Kulim', 'Puchong', 'Ampang', 'Seri Kembangan', 'Bangi',
         'Semenyih', 'Pelabuhan Klang', 'Kapar', 'Meru', 'Kertih', 'Cukai', 'Dungun', 'Mersing', 'Kota Tinggi', 'Gelang Patah', 'Pontian Kechil',
         'Singapore', 'Bandar Seri Begawan', 'Hat Yai', 'Songkhla']
for n in MAJOR:
    for i in idx.get(n.lower(), []):
        places[i][6] = 2
ALIAS = {('Pelabuhan Klang', None): ['Port Klang'], ('Malacca', None): ['Melaka', 'Melaka Bandar'], ('Cukai', None): ['Kemaman', 'Chukai'],
         ('Kertih', None): ['Kerteh'], ('Taman Senai', None): ['Senai'], ('Perai', None): ['Prai', 'Seberang Perai'],
         ('Temerluh', None): ['Temerloh'], ('Bentong Town', None): ['Bentong'], ('Pontian Kechil', None): ['Pontian'],
         ('Selayang Baru Utara', None): ['Selayang'], ('Kampung Baharu Nilai', None): ['Nilai'], ('Bandar Labuan', None): ['Victoria', 'Labuan town'],
         ('George Town', None): ['Penang', 'Pulau Pinang', 'Georgetown'], ('Johor Bahru', None): ['JB', 'Johor Baru'],
         ('Kuala Lumpur', None): ['KL'], ('Petaling Jaya', None): ['PJ'], ('Subang Jaya', None): ['USJ'],
         ('Alor Setar', None): ['Alor Star'], ('Kota Bharu', None): ['Kota Baru'], ('Seri Kembangan', None): ['Serdang'],
         ('Bandar Seri Begawan', None): ['BSB Brunei']}
for (n, s), al in ALIAS.items():
    i = find(n, s)
    if i is None:
        print('alias target missing', n)
        continue
    places[i][5] += al
    places[i][6] = max(places[i][6], 2)
# logistics places — kind: p port, a airport, i industrial park, b border crossing
LOGI = [
    ('BoilerMech, Subang (Taman Perindustrian Subang)', 3.0300, 101.5840, 'i', 'Selangor',
     ['BoilerMech', 'Boilermech, Subang', 'Boilermech Subang', 'BoilerMech Sdn Bhd', 'BSB', 'Taman Perindustrian Subang', 'Jalan Subang 8']),
    ('Pulau Indah Industrial Park', 2.9320, 101.3120, 'i', 'Selangor', ['Pulau Indah', 'PKFZ', 'Port Klang Free Zone']),
    ('Gebeng Industrial Estate', 3.9700, 103.3700, 'i', 'Pahang', ['Gebeng']),
    ('Pengerang Integrated Petroleum Complex', 1.3700, 104.1250, 'i', 'Johor', ['PIPC', 'RAPID Pengerang']),
    ('Kulim Hi-Tech Park', 5.4200, 100.5900, 'i', 'Kedah', ['KHTP']),
    ('KLIA (Kuala Lumpur International Airport)', 2.7456, 101.7099, 'a', 'Selangor', ['KLIA', 'KLIA cargo', 'MASkargo']),
    ('Penang International Airport', 5.2971, 100.2770, 'a', 'Penang', ['Bayan Lepas airport']),
    ('Senai International Airport', 1.6413, 103.6700, 'a', 'Johor', ['Senai airport']),
    ('Bukit Kayu Hitam (border)', 6.5150, 100.4200, 'b', 'Kedah', ['Bukit Kayu Hitam', 'BKH']),
    ('Johor Bahru checkpoint (Bangunan Sultan Iskandar)', 1.4630, 103.7650, 'b', 'Johor', ['CIQ JB', 'BSI']),
    ('Woodlands Checkpoint', 1.4450, 103.7690, 'b', 'Singapore', ['Woodlands']),
    ('Tuas Checkpoint', 1.3480, 103.6360, 'b', 'Singapore', ['Second Link', 'Tuas']),
]
# ports: the same list the server sails between (backend/data/ports.json)
_MY_STATE = {'Westports': 'Selangor', 'Northport': 'Selangor', 'Tanjung Pelepas': 'Johor', 'Johor Port': 'Johor', 'Langsat': 'Johor',
             'Penang Port': 'Penang', 'Kuantan': 'Pahang', 'Kemaman': 'Terengganu', 'Lumut': 'Perak', 'Port Dickson': 'Negeri Sembilan',
             'Melaka': 'Melaka', 'Kuching': 'Sarawak', 'Sibu': 'Sarawak', 'Tanjung Manis': 'Sarawak', 'Bintulu': 'Sarawak', 'Miri': 'Sarawak',
             'Labuan': 'Labuan', 'Kota Kinabalu': 'Sabah', 'Sepanggar': 'Sabah', 'Kudat': 'Sabah', 'Sandakan': 'Sabah', 'Lahad Datu': 'Sabah', 'Tawau': 'Sabah'}
import os
for q in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'backend', 'data', 'ports.json'), encoding='utf-8'))['ports']:
    if q['country'] == 'Malaysia':
        state = next((v for k, v in _MY_STATE.items() if k in q['name']), '')
    elif q['country'] == 'Thailand' and q['lat'] < 7.7:
        state = 'Southern Thailand'
    else:
        state = q['country']
    if state not in STATES:
        STATES.append(state)
    al = list(q['aliases'])
    if q['country'] != 'Malaysia':
        # a port abroad is also found by its city ("Surabaya", "Jakarta", "Shanghai", "Rotterdam") — the trip goes to its port
        m = re.search(r'\(([^)]+)\)', q['name'])
        base = re.sub(r'\s*\(.*$', '', q['name'])
        base = re.sub(r'^(Port of|Ports of)\s+|\s+(Port|Islamic Port|International Port|Port \(.*)$', '', base).strip()
        for city in ([m.group(1)] if m else []) + [base]:
            city = city.strip()
            if city and city != q['country'] and not re.search(r'\d', city) and city.lower() != q['name'].lower() \
                    and city.lower() not in [a.lower() for a in al]:
                al.append(city)
    LOGI.append((q['name'], q['lat'], q['lon'], 'p', state, al))
for n, la, lo, k, s, al in LOGI:
    add(n, la, lo, k, st(s), al, 3)
# postcodes → the town with that name in the same state; when it is not in GeoNames the nearest postcode of the same
# state that is (Malaysian postcodes are numbered by area) — flagged approximate, the app geocodes it online first
norm = lambda s: re.sub(r'\b(kampung|kg|bandar|taman|pekan|pusat bandar|seri|sri)\b', '', s.lower().replace('tanjong', 'tanjung').replace('ayer', 'air').replace('-', ' ')).strip()
nidx = {}
for i, p in enumerate(places):
    for k in [p[0]] + p[5]:
        nidx.setdefault((norm(k), p[4]), i)
pc = {}
unmatched = []
data = json.load(open(pdir + '/all.json', encoding='utf-8'))
for s in data['state']:
    sidx = st(s['name'])
    for c in s['city']:
        name = re.sub(r'\s+\d+$', '', c['name']).strip()
        i = nidx.get((norm(name), sidx))
        if i is None:
            unmatched.append((name, sidx, c['postcode']))
            continue
        for code in c['postcode']:
            pc[code] = i
known = sorted(pc)
for name, sidx, codes in unmatched:
    near = [k for k in known if places[pc[k]][4] == sidx]
    if not near:
        continue
    base = min(near, key=lambda k: abs(int(k) - int(codes[0])))
    j = add(name, places[pc[base]][1], places[pc[base]][2], 'q', sidx, [], 0)   # q = position approximate
    for code in codes:
        pc[code] = j
print(len(places), 'places,', len(pc), 'postcodes,', len(unmatched), 'postcode towns placed approximately')
compact = [[p[0], p[1], p[2], p[3] + (str(p[6]) if p[6] else ''), p[4]] + ([p[5]] if p[5] else []) for p in places]
pcs = {}
for code, i in pc.items():
    pcs.setdefault(i, []).append(code)
js = ('/* BoilerMech 1C38 — places for From / To (generated by tools/build_places.py; do not edit by hand).\n'
      '   Towns: GeoNames cities1000, CC BY 4.0 (geonames.org). Postcodes: malaysia-postcodes, MIT (Asyraf Hussin).\n'
      '   Row: [name, lat, lon, kind(+rank), state, aliases?] · kind t town, p port, a airport, i industrial, b border, q approximate */\n'
      'window.BM_PLACES_DATA={v:"1c39",local:'+str(MY_STATES)+',states:' + json.dumps(STATES) + ',p:' + json.dumps(compact, ensure_ascii=False, separators=(',', ':')) +
      ',pc:' + json.dumps({str(k): ','.join(v) for k, v in pcs.items()}, separators=(',', ':')) + '};\n')
open(out, 'w', encoding='utf-8').write(js)
print(len(js), 'bytes')
