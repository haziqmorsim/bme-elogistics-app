"""1D53 (asked): every kind of lorry is read as what it is ("Low boy 45ft" was read as "Lorry 45ft", "Lorry 10T with crane" as "Lorry 10T"), in a list, a table, a grid
and a sentence, and the server knows it as the browser does. Synthetic only."""
import json
import os
import subprocess
import sys
from email.message import EmailMessage
from pathlib import Path

for k in list(os.environ):
    if 'ANTHROPIC' in k or k.startswith('BM_AI') or 'DATABASE_URL' in k:
        os.environ.pop(k)
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))
import ai_quote_read as A  # noqa: E402
import quote_kinds as K  # noqa: E402
import quote_loads as QL  # noqa: E402

passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, info)


SIG = '<p>Best regards,</p><p>Alex Example</p><p>Nova Freight Services Sdn. Bhd.</p>'
HEAD = '<p>Dear Lily,</p><p>Our quotation for transport from Boilermech Subang to Kulim, Kedah:</p>'


def tb(rows):
    return '<table border=1>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows) + '</table>'


def read(html):
    e = EmailMessage()
    e['From'], e['To'], e['Subject'], e['Date'] = 'Alex Example <alex@novafreight.example.com>', 'Lily <lily@boilermech.example>', 'Quotation', 'Tue, 15 Dec 2026 10:20:00 +0800'
    e.set_content('see the table')
    e.add_alternative('<html><body>' + html + '</body></html>', subtype='html')
    return A.read_saving(e.as_bytes(), 'q.eml')['record']


KINDS = {'Low boy 45ft': '45ft low loader', 'L/loader 45ft': '45ft low loader', 'Lo-loader 45ft': '45ft low loader', 'Lowbeder 40ft': '40ft low loader', 'Low loader 45ft': '45ft low loader', 'Side loader 40ft': '40ft side loader', 'Curtain sider 40ft': '40ft',
         'Flatbed 40ft': '40ft platform', 'Platform 30T 45ft': '45ft platform', 'Platform trailer 40ft': '40ft platform', 'Tipper 10T': '10T tipper', 'Self loader 10T': '10T self loader', 'Lorry 10T with crane': '10T crane', 'HIAB 10T': '10T crane', 'Tanker lorry 20T': '20T tanker', 'Refrigerated lorry 5T': '5T reefer',
         'Step deck 40ft': '40ft step deck', 'Extendable trailer 60ft': '60ft extendable', 'Multi axle trailer 60ft': '60ft modular', 'Van 1T': '1T', 'High fence lorry 5T': '5T', 'Tilt tray 10T': '10T self loader', 'Lorry 10T 24ft': '10T'}
LAY = {
    'list': lambda n: HEAD + f'<p>{n} : RM 1,850.00 per trip</p><p>Lorry 3T 14ft : RM 950.00 per trip</p>' + SIG,
    'table': lambda n: HEAD + tb([['Description', 'Unit', 'Rate (RM)'], [n, 'Trip', '1,850.00'], ['Lorry 3T 14ft', 'Trip', '950.00']]) + SIG,
    'grid': lambda n: HEAD + tb([['Destination', n, 'Lorry 3T 14ft'], ['Kulim, Kedah', '1,850.00', '950.00']]) + SIG,
    'sentence': lambda n: f'<p>Dear Lily,</p><p>We can offer RM 1,850.00 per trip for delivery from Boilermech Subang to Kulim, Kedah by {n}.</p>' + SIG}
for lay, make in LAY.items():
    for n, want in KINDS.items():
        L = [l for l in read(make(n))['lines'] if l.get('rate')]
        got = [QL.vehicle_of({'type': l['type'], 'uom': 'TRIP'}) for l in L if l['rate'] == 1850]
        check(f'{lay}: {n}', got == [want] and len(L) == (1 if lay == 'sentence' else 2), [(l['type'], l['rate']) for l in L])
r = read(LAY['table']('Curtain sider 40ft'))
check('its own words, not "Lorry curtain sider"', r['lines'][0]['type'] == 'Curtain sider 40ft', r['lines'][0]['type'])
r = read(HEAD + tb([['Destination', '10T open lorry', '10T box lorry'], ['Kulim, Kedah', '800.00', '900.00']]) + SIG)
check('two bodies of one size in a grid', sorted(l['rate'] for l in r['lines'] if l.get('rate')) == [800, 900], r['lines'])

# the server and the browser: the same vehicle, the same kind of fee, the same loads
P = [{'id': str(i), 'mode': 'Land', 'supplier': 'S', 'origin': 'A', 'destination': 'B', 'lines': [{'type': t, 'rate': 100 + j, 'uom': 'TRIP', 'cond': ''} for j, t in enumerate(T)]} for i, T in enumerate(
    [[n, 'Lorry 10T 24ft'] for n in KINDS] + [['Trailer', 'Low loader'], ['Van', 'Lorry 10T'], ['Transport charges', 'Lorry 10T'], ['Prime mover', 'Trailer'], ['High fence lorry 40ft', 'Curtain sider 40ft'], ['10T open lorry', '10T box lorry'], ['Lowbed 40ft', 'Low loader 40ft', '40ft trailer']])]
js = ("global.window=globalThis;global.document={addEventListener(){}};for(const f of ['fee_names.js','fee_types.js','quote_record_calc.js'])require(process.argv[1]+'/'+f);const Q=BMQuoteCalc;"
      "console.log(JSON.stringify(JSON.parse(require('fs').readFileSync(0,'utf8')).map(r=>[r.lines.map(l=>[Q.vehicleOf(l,'LORRY'),Q.bucketOf(l,r),Q.hardOf(l.type),Q.softOf(l.type)]),Q.loads(r).map(k=>Q.forLoad(r,k).lines.map(l=>l.type).join('+')).sort()])))")
J = json.loads(subprocess.run(['node', '-e', js, str(ROOT / 'web')], input=json.dumps(P), capture_output=True, text=True, check=True).stdout)
for x, (lines, loads) in zip(P, J):
    name = ' + '.join(l['type'] for l in x['lines'])
    check('same vehicle: ' + name, [[QL.vehicle_of(l), K.kind(l, x), QL.hard_of(l['type']), QL.soft_of(l['type'])] for l in x['lines']] == lines, lines)
    mine = sorted('+'.join(l['type'] for l in QL.for_load(x, k)['lines']) for k in QL.loads(x))
    check('same loads: ' + name, mine == loads, (mine, loads))
# an invoice against the job, and the earlier prices of a fee: the same lorry in other words is found, another lorry never is
import itertools  # noqa: E402
import invoice_verification as V  # noqa: E402
import same_price as SP  # noqa: E402

G = {'10T': ['Lorry 10T 24ft', '10T lorry', '24 ft lorry, below 10T'], '40ft': ['Lorry 20T 40ft', '40ft trailer', '40 ft lorry, below 22T'], 'low 45': ['Low loader 45ft', 'Low boy 45ft', 'Lowbed 45ft', 'L/loader 45ft', 'Lo-loader 45ft'],
     'low 40': ['Low loader 40ft', 'Low boy 40ft'], 'tipper': ['Tipper 10T', '10 ton tipper', 'Dump truck 10T'], 'side': ['Side loader 40ft', '40ft sideloader'], 'self': ['Self loader 10T', 'Self-loader lorry 10T'],
     'crane': ['HIAB 10T', 'Lorry 10T with crane', 'Lorry crane 10T'], '1T': ['Lorry 1T 10ft', '1 ton lorry'], 'step': ['Step deck 40ft']}
for (g, X), (h, Y) in itertools.product(G.items(), G.items()):
    for a, b in itertools.product(X, Y):
        check(f'invoice: {a} / {b}', (V.match_score(a, b) >= .7) == (g == h), V.match_score(a, b))
        old = dict(id=1, source='journey', fee=b, feeText=b, origin='Boilermech, Subang', dest='Taiping, Perak', uom='TRIP', qty=1, unitRate=100, net=100, supplier='X', date='2026-11-10', equipment=[])
        check(f'earlier price: {a} / {b}', (SP.why_not(SP.Ask(a, 'Boilermech, Subang', 'Taiping, Perak', '', 'TRIP'), old) == '') == (g == h))
check('a fee that only names a lorry is no lorry', V.lorry_score('Waiting time, lorry 10T', 'Lorry 10T') is None and V.lorry_score('Haulage 40HC', 'Lorry 20T 40ft') is None)
print(f'test_v1d53: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
