"""1C85 (5): AI Verification pairs every invoice fee with the right quoted fee, whatever the supplier calls it ("Billing of
landing fee" on the quotation, "BL fee" on the invoice), and never pairs two different fees ("Surrender B/L" is the telex
release, "THC rate increase" is not the THC, LSS and LSF are two charges). Synthetic fee names only."""
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
import invoice_verification as IV  # noqa: E402

P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:900])


SAME = {
 'BL': ['Bill of Lading fee', 'Billing of Landing fee', 'Bill of Landing', 'Billing of lading', 'B/L fee', 'BL fee', 'B/L', 'BL', 'B.L. fee', 'OBL fee', 'B/L charges', 'BL charges', 'Bill of lading (B/L)', 'B/L issuance fee', 'BL issuance', 'Bill Lading', 'BILL OF LADING FEES', 'B-L fee', 'Bill of lading charge'],
 'DO': ['D/O fee', 'DO fee', 'Delivery order', 'D.O. charges', 'DO charges', 'Delivery Oder fee', 'Delivery order fee', 'D/O charges'],
 'THC': ['THC', 'Terminal handling charges', 'T.H.C.', 'Terminal Handling Charge (THC)', 'Terminal charges', 'THC charges', 'Terminal handing charges', 'Terminal Handling'],
 'OF': ['Ocean freight', 'O/F', 'Sea freight', 'Seafreight', 'Ocean Freight charges', 'Basic ocean freight', 'OFR', 'Sea Frt', 'Freight charges'],
 'EDI': ['EDI', 'EDI charges', 'EDI fee', 'Dagang Net', 'E.D.I. fee', 'EDI transmission fee'],
 'CC': ['Customs clearance', 'Custom clearance', 'Customs clearance fee', 'Custom clearence', 'Customs brokerage'],
 'DECL': ['Declaration fees', 'K1 declaration', 'Customs declaration', 'K2 declaration fee', 'Custom form', 'Customs form fee'],
 'FWD': ['Forwarding charges', 'Forwarding chargers', 'FWDG', 'Forwarding fee', 'Forwarding'],
 'DOC': ['Documentation', 'Doc fee', 'Documentation fee', 'Documents charges', 'Documentation charges', 'Docs'],
 'VGM': ['VGM', 'VGM key in charges', 'VGM fee', 'Verified gross mass', 'V.G.M.'],
 'SEAL': ['Seal fee', 'Seal charges', 'Seal'],
 'EFC': ['EFC', 'EFC charges', 'E.F.C', 'EFC fee'],
 'BAF': ['BAF', 'Bunker adjustment factor', 'Bunker surcharge', 'Bunker charges'],
 'EBS': ['EBS', 'Emergency bunker surcharge', 'Emergency Bunker Surcharge (EBS)'],
 'FAF': ['FAF', 'Fuel adjustment factor', 'Fuel surcharge'],
 'CMC': ['CMC', 'Container maintenance charges', 'Container maintenance', 'C.M.C.'],
 'RR': ['RR', 'Rate restoration', 'Rate restoration charges', 'Rate Restoration (RR)'],
 'DGATE': ['Depot gate charges', 'Depot gate', 'DGC', 'Depot gate fee'],
 'STORAGE': ['Storage', 'Storage charges', 'Warehouse storage', 'Storage fee'],
 'INS': ['Insurance', 'Marine insurance', 'Insurance premium'],
 'FUM': ['Fumigation', 'Fumigation fees', 'Fumigation charges', 'Fumigaton fee'],
 'TELEX': ['Telex release', 'Telex', 'Surrender B/L', 'Telex release fee'],
 'SMK': ['SMK', 'SMK charges', 'SMK fee'],
 'TRANSPORT': ['Transportation charges', 'Haulage', 'Trucking', 'Transport', 'Haulage charges', 'Transportation', 'Delivery charges', 'Lorry transport'],
 'CRANE': ['Crane', 'Crane hire', 'Crane charges', 'Mobile crane'],
 'FORKLIFT': ['Forklift', 'Forklift handling', 'Fork lift charges', 'Forklift fee'],
 'WAIT': ['Waiting time', 'Waiting charges', 'Standby charges', 'Waiting time chargers'],
 'DET': ['Detention', 'Detention charges', 'Container detention'],
 'DEM': ['Demurrage', 'Demurrage charges', 'Port demurrage'],
 'LCL': ['LCL handling', 'LCL charges', 'CFS charges', 'LCL handling chargers'],
 'HAND': ['Handling charges', 'Handling fee', 'Handling'],
 'AGENCY': ['Agency fee', 'Agency charges', 'Shipping agency fee'],
 'PORT': ['Port charges', 'Port dues'],
 'OOG': ['OOG surcharge', 'Out of gauge surcharge', 'OOG'],
 'OW': ['Overweight surcharge', 'Over weight', 'Overweight'],
 'OL': ['Overlength surcharge', 'Over length surcharge', 'Overlength'],
 'LIFTON': ['Lift on', 'L/O', 'Lift-on charges'],
 'LIFTOFF': ['Lift off', 'L/F', 'Lift-off charges'],
 'LSS': ['LSS', 'LSS surcharge'],
 'LSF': ['LSF', 'Low sulphur fuel'],
 'CUSTEXAM': ['Customs examination', 'Custom examination', 'Customs inspection'],
 'THCRI': ['THC rate increase', 'Terminal handling rate increase'],
 'HAULREC': ['Haulage recovery', 'Haulage recovery surcharge'],
 'COSTREC': ['Cost recovery surcharge', 'Operation cost recovery'],
 'AGREC': ['Agency recovery cost', 'Agency recovery'],
 'GRI': ['GRI', 'General rate increase'],
 'PSS': ['PSS', 'Peak season surcharge'],
 'DUTY': ['Import duty', 'Duty', 'Duties and taxes'],
 'SURVEY': ['DG survey', 'DG surveyor fees', 'DG surveyor'],
}
groups = list(SAME.items())
miss = [(g, a, b, IV.match_score(a, b)) for g, names in groups for i, a in enumerate(names) for b in names[i + 1:] if IV.match_score(a, b) < .70]
check('every name of a fee pairs with every other name of it (%d pairs)' % sum(len(n) * (len(n) - 1) // 2 for _, n in groups), not miss, miss[:12])
wrong = [(a, b, IV.match_score(a, b)) for gi, (g1, n1) in enumerate(groups) for g2, n2 in groups[gi + 1:] for a in n1 for b in n2 if IV.match_score(a, b) >= .70]
check('two different fees never pair', not wrong, wrong[:12])
for a, b in (('Surrender B/L', 'B/L fee'), ('Haulage recovery', 'Haulage'), ('LSS', 'LSF'), ('THC surcharge', 'THC'), ('Lift on', 'Lift off'),
             ('Stuffing charges', 'Unstuffing charges'), ('Transport 20T', 'Transport 40FT'), ('Documentation', 'B/L fee'), ('Forwarding', 'Customs clearance'),
             ('Ocean freight', 'Road freight'), ('THC origin', 'THC destination')):
    check('different fees: %s / %s' % (a, b), IV.match_score(a, b) < .70, IV.match_score(a, b))
check('a separately billed part of a fee is only a candidate ("B/L amendment" / "B/L fee")', IV.match_score('B/L amendment fee', 'B/L fee') < .70)
check('a fee inside a bundled quoted line still pairs ("SMK fee" / "Bill of Lading/SMK/Telex")', IV.match_score('SMK fee', 'Bill of Lading/SMK/Telex') >= .70)
check('misspellings: "Terminal hadling", "Trandport", "Long lenght"', IV.match_score('Terminal hadling charges', 'THC') >= .70
      and IV.match_score('Trandport charges', 'Transport charges') >= .70 and IV.match_score('Long lenght surcharges', 'Overlength surcharge') >= .70)
check('a long text that only holds a fee word is not paired by that word', IV.match_score('To supply labour and material to fabricate the steel platform and stairs', 'Unloading labour at site') < .80)

# a whole invoice against a whole quotation: each invoice fee to its own quoted fee, with amounts equal or not
Q=['Ocean freight','THC','THC rate increase','Bill of Lading fee','Telex release','Documentation fee','EDI charges','Delivery order fee','LSS','LSF',
   'Emergency bunker surcharge','Container maintenance charges (CMC)','Rate restoration','Haulage','Haulage recovery surcharge','Depot gate charges',
   'Forwarding charges','Customs clearance','Declaration fees','Customs examination','Seal fee','VGM','Lift on','Lift off','Stuffing charges','Unstuffing charges',
   'Storage charges','Waiting time','Forklift','Crane hire','Fumigation','Insurance','Overlength surcharge','OOG surcharge','Port charges','Agency fee','Handling charges','LCL handling']
cands=[{'id':'q%d'%i,'description':d,'total':100.0+i*7.13,'qty':1,'uom':'UNIT'} for i,d in enumerate(Q)]
INV={'Sea freight':'Ocean freight','Terminal handling charges':'THC','T.H.C. rate increase':'THC rate increase','BL FEE':'Bill of Lading fee',
     'Surrender B/L':'Telex release','DOCUMENT FEE':'Documentation fee','Dagang Net':'EDI charges','D/O CHARGES':'Delivery order fee','LSS surcharge':'LSS','Low sulphur fuel (LSF)':'LSF',
     'EBS':'Emergency bunker surcharge','cmc':'Container maintenance charges (CMC)','RR':'Rate restoration','Trucking charges':'Haulage','HAULAGE RECOVERY':'Haulage recovery surcharge',
     'DEPO GATE CHARGE':'Depot gate charges','FORWARDING CHARGERS':'Forwarding charges','Custom clearence':'Customs clearance','K1 declaration':'Declaration fees',
     'CUSTOM EXAMINATION':'Customs examination','CONTAINER SEAL':'Seal fee','VGM KEY IN CHARGES':'VGM','L/O':'Lift on','LIFT OFF CHARGES':'Lift off','STUFFING FEE':'Stuffing charges',
     'DEVANNING':'Unstuffing charges','WAREHOUSE STORAGE':'Storage charges','STANDBY CHARGES':'Waiting time','FORK LIFT CHARGES':'Forklift','CRANAGE':'Crane hire','FUMIGATION FEES':'Fumigation',
     'MARINE INSURANCE':'Insurance','Long Lenght Surcharges':'Overlength surcharge','Out of gauge surcharge':'OOG surcharge','PORT DUES':'Port charges','SHIPPING AGENCY FEE':'Agency fee',
     'HANDLING FEE':'Handling charges','CFS CHARGES':'LCL handling'}
for b_name in ('Billing of Landing fee', 'BL FEE'):
    inv = dict(INV)
    inv.pop('BL FEE' if b_name != 'BL FEE' else 'Billing of Landing fee', None)
    for same_amount in (False, True):
        lines = []
        for i, (d, want) in enumerate(inv.items()):
            q = next(c for c in cands if c['description'] == want)
            lines.append({'description': d, 'netRM': q['total'] if same_amount else 55.0 + i * 3.31, 'quantity': 1, 'uom': 'UNIT'})
        prop = IV.proposed_matches([dict(l) for l in lines], cands)
        bad = [(d, (prop.get(i) or (0, {}))[1].get('description')) for i, (d, want) in enumerate(inv.items()) if not prop.get(i) or prop[i][1]['description'] != want]
        check('a whole invoice (%d fees, %s, %s) pairs every fee with its own quoted fee' % (len(inv), b_name, 'same amounts' if same_amount else 'other amounts'), not bad, bad)
print('V1C85 FEE MAPPING TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
