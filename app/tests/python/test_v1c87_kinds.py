"""1C87 · the kind of every fee — freight, port & handling, customs & documents, delivery & haulage, other — the same in
the browser (BMQuoteCalc.bucketOf) and on the server (quote_kinds.kind), English and Malay, including fees a quotation
names in its own words. Synthetic fee names only."""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'backend')]
import quote_kinds as K  # noqa: E402

P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:600])


# (type, uom, section, expected kind)
CASES = [
    ('Ocean freight', 'W/M', '', 'freight'), ('O/F Example Port A - Example Port B', 'CONT', '', 'freight'), ('Sea Frt', 'CBM', '', 'freight'),
    ('Air freight', 'KG', '', 'freight'), ('Fuel surcharge', 'KG', '', 'freight'), ('BAF', '%', '', 'freight'), ('LSS', 'W/M', '', 'freight'),
    ('Low sulphur surcharge', 'W/M', '', 'freight'), ('Emergency bunker surcharge', 'W/M', '', 'freight'), ('Peak season surcharge', 'CONT', '', 'freight'),
    ('Rate restoration (RR)', 'W/M', '', 'freight'), ('Container maintenance charges (CMC)', 'W/M', '', 'freight'), ('VGM', 'CONT', '', 'freight'),
    ('All-in rate door to door', 'LOT', '', 'freight'), ('Door to door all in', 'W/M', '', 'freight'), ('Example Port to Example Town', 'CBM', '', 'freight'),
    ('Tambang laut', 'CBM', '', 'freight'), ('Barge 300ft', 'TRIP', '', 'freight'), ('Landing craft (LCT) 250ft', 'TRIP', '', 'freight'),
    ('Tug & barge', 'TRIP', '', 'freight'), ('40HC', 'CONT', '', 'freight'), ('20GP', 'CONT', '', 'freight'),
    ('THC', 'CONT', '', 'port'), ('Terminal handling charges', 'W/M', '', 'port'), ('CFS charges', 'W/M', '', 'port'), ('LCL charges', 'W/M', '', 'port'),
    ('Storage charges', 'DAY', '', 'port'), ('Detention', 'DAY', '', 'port'), ('Demurrage', 'DAY', '', 'port'), ('Seal', 'CONT', '', 'port'),
    ('Gate charges', 'UNIT', '', 'port'), ('Lift on / lift off', 'CONT', '', 'port'), ('Stevedoring', 'LOT', '', 'port'), ('Removal charges', 'W/M', '', 'port'),
    ('Wharfage', 'TON', '', 'port'), ('Caj pengendalian', 'SET', '', 'port'), ('Simpanan gudang', 'DAY', '', 'port'), ('Container unstuffing', 'CONT', '', 'port'),
    ('Handling charges', 'UNIT', '', 'port'), ('Attendance fee', 'SHPT', '', 'docs'),
    ('Customs clearance', 'SET', '', 'docs'), ('K1 declaration', 'SET', '', 'docs'), ('Forwarding fee', 'SHPT', '', 'docs'), ('Documentation fee', 'BL', '', 'docs'),
    ('B/L fee', 'BL', '', 'docs'), ('Bill of lading', 'BL', '', 'docs'), ('D/O fee', 'SET', '', 'docs'), ('Delivery order', 'SET', '', 'docs'), ('EDI fee', 'SET', '', 'docs'),
    ('SMK fee', 'SHPT', '', 'docs'), ('Permit application', 'SET', '', 'docs'), ('MITI / MICCI submission fee', 'SET', '', 'docs'), ('Agency fee', 'SHPT', '', 'docs'),
    ('Upah kastam', 'SET', '', 'docs'), ('Borang K2', 'SET', '', 'docs'), ('Caj dokumen', 'SET', '', 'docs'), ('Import duty + import SST', 'SHPT', '', 'docs'),
    ('Airway bill', 'SET', '', 'docs'), ('Courier of documents', 'SET', '', 'docs'), ('Telex release', 'BL', '', 'docs'), ('Custom examination', 'SET', '', 'docs'),
    ('Delivery charges - normal truck', 'TRIP', '', 'haul'), ('Transportation charges ex Example Port CFS', 'TRIP', '', 'haul'), ('Haulage to Example Town', 'CONT', '', 'haul'),
    ('10T lorry', 'TRIP', '', 'haul'), ('20T 40ft', 'TRIP', '', 'haul'), ('3 ton lorry', 'TRIP', '', 'haul'), ('10-wheeler', 'TRIP', '', 'haul'), ('Flatbed trailer 40ft', 'TRIP', '', 'haul'),
    ('Lowbed', 'TRIP', '', 'haul'), ('Pick-up from Example Town', 'TRIP', '', 'haul'), ('Lorry crane 10T', 'DAY', '', 'haul'), ('Mobile crane 50T', 'DAY', '', 'haul'),
    ('Forklift', 'HOUR', '', 'haul'), ('Rigger', 'DAY', '', 'haul'), ('Manpower for unloading', 'DAY', '', 'haul'), ('Unloading at site', 'TRIP', '', 'haul'),
    ('Mobilisation', 'LOT', '', 'haul'), ('Waiting time', 'HOUR', '', 'haul'), ('Overnight charges', 'DAY', '', 'haul'), ('Toll', 'TRIP', '', 'haul'),
    ('Escort vehicle', 'TRIP', '', 'haul'), ('Pengangkutan lori 10 tan', 'TRIP', '', 'haul'), ('Upah memunggah', 'TRIP', '', 'haul'), ('Caj menunggu', 'HOUR', '', 'haul'),
    ('Treler 40 kaki', 'TRIP', '', 'haul'), ('Penghantaran ke tapak', 'TRIP', '', 'haul'), ('Transport from factory to barge jetty', 'TRIP', '', 'haul'),
    ('Container haulage charges', 'CONT', '', 'haul'), ('Inland charges', 'SHPT', '', 'haul'),
    ('Fumigation', 'CBM', '', 'other'), ('ISPM certificate', 'SET', '', 'other'), ('Marine insurance', '%', '', 'other'), ('Insurans kargo', '%', '', 'other'),
    ('Cancellation charges', 'CONT', '', 'other'), ('Bank charges', 'TXN', '', 'other'), ('Others', 'SHPT', '', 'other'), ('Any other incidental charges', 'SHPT', '', 'other'),
    ('Lain-lain', 'SET', '', 'other'),
    # by the heading when the name says nothing
    ('Service charge', 'SHPT', 'Ocean freight', 'port'), ('Charge A', 'SET', 'Delivery', 'haul'), ('Charge B', 'SET', 'Customs clearance', 'docs'),
    ('Charge C', 'SET', 'Destination charges - Example Port', 'port'), ('Charge D', 'SET', 'Sea freight', 'freight'), ('Charge E', 'SET', '', 'other'),
]


def js_kinds(rows):
    node = shutil.which('node')
    if not node:
        return None
    prog = ("const fs=require('fs'),vm=require('vm'),path=require('path');const W={};W.window=W;const c=vm.createContext(W);"
            "for(const f of ['fee_names.js','fee_types.js','quote_aligner.js','quote_record_calc.js'])vm.runInContext(fs.readFileSync(path.join(process.argv[1],'web',f),'utf8'),c);"
            "const rows=JSON.parse(fs.readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(rows.map(r=>W.BMQuoteCalc.bucketOf(r.l,r.rec))))")
    p = subprocess.run([node, '-e', prog, ROOT], input=json.dumps(rows), capture_output=True, text=True, encoding='utf-8')
    if p.returncode:
        raise RuntimeError(p.stderr[-800:])
    return json.loads(p.stdout)


rows = [{'l': {'type': t, 'uom': u, 'section': s}} for t, u, s, _ in CASES]
py = [K.kind(r['l']) for r in rows]
for (t, u, s, want), got in zip(CASES, py):
    check(f'server: "{t}" ({u}{", " + s if s else ""}) is {want}', got == want, got)
js = js_kinds(rows)
if js is not None:
    diff = [(c[0], a, b) for c, a, b in zip(CASES, py, js) if a != b]
    check('browser and server give every fee the same kind', not diff, diff)
# a kind read or set on the fee wins; a container size is the haulage on a land quotation
check('a kind set on the fee is kept', K.kind({'type': 'THC', 'kind': 'other'}) == 'other')
check('an unknown kind is ignored', K.kind({'type': 'THC', 'kind': 'nonsense'}) == 'port')
check('40HC on a land quotation is the haulage', K.kind({'type': '40HC', 'uom': 'CONT'}, {'mode': 'Land'}) == 'haul')
extra = [{'l': {'type': '40HC', 'uom': 'CONT'}, 'rec': {'mode': 'Land'}}, {'l': {'type': 'Service fee', 'uom': 'SET', 'kind': 'haul'}}]
js2 = js_kinds(extra)
if js2 is not None:
    check('the browser agrees on those', js2 == ['haul', 'haul'], js2)
# the fee families the same as quote_aligner.js for the common names
check('families: O/F, THC, K1, D/O, lorry', [K.family(x) for x in ('O/F', 'T.H.C.', 'K1 declaration', 'D/O fee', 'Lorry 10T to Example Town')]
      == ['OCEAN_FREIGHT', 'THC', 'CUSTOMS', 'DELIVERY_ORDER', 'HAULAGE'], [K.family(x) for x in ('O/F', 'T.H.C.', 'K1 declaration', 'D/O fee', 'Lorry 10T to Example Town')])
print(f'{P} passed, {F} failed')
sys.exit(1 if F else 0)
