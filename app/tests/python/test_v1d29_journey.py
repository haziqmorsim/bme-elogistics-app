"""1D29 · the service each fee is suggested to go to in Journey: with the job, its heading and the fees filed before. Synthetic only."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'backend'))
import journey_suggest as J  # noqa: E402

P = 0
def check(name, ok, info=''):
    global P
    assert ok, ('FAIL', name, info)
    P += 1


# (the job: type, from, to), [(fee on the invoice, heading of the job's fee, the services that are right)]
JOBS = [
    (('Export', 'Boilermech, Subang', 'Jakarta, Indonesia'), [
        ('Ocean Freight 40HC', '', '05A'),
        ('Sea freight', '', '05A'),
        ('THC 40HC', '', '04B'),
        ('Terminal Handling Charges', '', '04B'),
        ('B/L Fee', '', '04A'),
        ('Bill of Lading', '', '04A'),
        ('Documentation Fee', '', '04A'),
        ('EDI Fee', '', '04A'),
        ('VGM', '', '04A'),
        ('Seal Fee', '', '04D'),
        ('Telex Release', '', '04A'),
        ('Forwarding Charges', '', '04C'),
        ('Customs Clearance', '', '04C'),
        ('K2 Declaration', '', '04C'),
        ('Custom Declaration (Export)', '', '04C'),
        ('Haulage 40ft', '', '02D'),
        ('Haulage Subang to Westport', '', '02D'),
        ('Trucking to port', '', '02D'),
        ('Lorry 10T to Port Klang', '', '02D'),
        ('Transportation charges', '', '02D'),
        ('Depot gate charges', '', '04D'),
        ('Port dues', '', '04B'),
        ('Wharfage', '', '04B'),
        ('Lift on lift off', '', '04B'),
        ('BAF', '', '05B'),
        ('LSS', '', '05B'),
        ('Low Sulphur Surcharge', '', '05B'),
        ('Emergency bunker surcharge', '', '05B'),
        ('Peak season surcharge', '', '05B'),
        ('War risk surcharge', '', '05B'),
        ('GRI', '', '05B'),
        ('Marine Insurance', '', '05C'),
        ('Fumigation 40HC', '', '03C'),
        ('Heat treatment certificate', '', '03C'),
        ('Certificate of Origin', '', '04A 04H'),
        ('Stuffing', '', '03B'),
        ('Warehouse storage', '', '03A'),
        ('Wooden case packing', '', '01A'),
        ('Lashing and choking', '', '01A'),
        ('Crane loading at factory', '', '01B'),
        ('Mobile crane at port', '', '04F'),
        ('Port storage charge', '', '03A'),
        ('Detention', '', '03A'),
        ('OOG surcharge', '', '05B'),
        ('Cargo survey', '', '04E'),
        ('COC inspection', '', '04H 04E'),
        ('ISPS', '', '04B'),
        ('Agency fee', '', '04C'),
        ('Handling fee', '', '04B 04C'),
        ('Destination THC', '', '06B'),
        ('THC Jakarta', 'Destination charges', '06B'),
        ('D/O Fee', '', '06A'),
        ('Import customs clearance', '', '06C'),
        ('Import duty', '', '06E'),
        ('Delivery to site', 'Destination charges', '07D 07A'),
        ('Trucking Tanjung Priok to site', 'Destination charges', '07D 07A'),
        ('Crane at site', '', '08A'),
        ('Unloading at site', '', '08A'),
        ('Escort', '', '02D 02G'),
        ('Toll', '', '02D 02G'),
        ('Waiting time', '', '02D 02G'),
        ('Overtime', '', '04C 02D 02G'),
        ('Fuel surcharge (haulage)', '', '02H'),
        ('SST', '', '04I'),
        ('Freight Rate Surcharge', '', '05B'),
        ('Container cleaning', '', '04B 04D 06D'),
        ('Agency recovery fee', '', '04D 04C'),
        ('AFS fee', '', '04A'),
        ('AMS', '', '04A'),
        ('Courier charges', '', '04A 04C'),
        ('Switch B/L', '', '04A'),
        ('Amendment fee', '', '04A'),
        ('Permit', '', '04C'),
        ('Consignment note', '', '04A'),
        ('40ft trailer to port', '', '02D'),
        ('40ft trailer to site', '', '07D'),
        ('Lorry port to site', '', '07D'),
        ('Transport Boilermech to Port Klang', '', '02D'),
    ]),
    (('Import', 'Shanghai, China', 'Boilermech, Subang'), [
        ('Ocean freight', '', '05A'),
        ('THC', '', '06B'),
        ('Terminal handling charge 20ft', '', '06B'),
        ('D/O Fee', '', '06A'),
        ('Delivery order fee', '', '06A'),
        ('EDI', '', '06A'),
        ('Documentation', '', '06A'),
        ('B/L fee', '', '06A 04A'),
        ('Customs clearance', '', '06C'),
        ('K1 Declaration', '', '06C'),
        ('Forwarding', '', '06C'),
        ('Import duty', '', '06E'),
        ('Import tax', '', '06E'),
        ('Haulage Port Klang to Subang', '', '07D 07A'),
        ('Haulage 40ft', '', '07D 07A'),
        ('Lorry to Boilermech', '', '07D 07A'),
        ('Transportation charges', '', '07D 07A'),
        ('Depot gate', '', '06D'),
        ('Container cleaning', '', '06D 06B'),
        ('Port charges', '', '06B'),
        ('Storage', '', '03A'),
        ('Demurrage', '', '03A'),
        ('Detention', '', '03A'),
        ('Unstuffing', '', '07G 03B'),
        ('Destuffing LCL', '', '07G 06B 03B'),
        ('LCL charges', '', '06B'),
        ('CFS charges', '', '06B'),
        ('Customs examination', '', '06C'),
        ('SIRIM permit', '', '06A 06C'),
        ('Agency fee', '', '06C'),
        ('Handling charges', '', '06B'),
        ('Ex-works pickup at factory in Shanghai', 'Origin charges', '02G 02D 01B 02B'),
        ('Origin THC', 'Origin charges', '04B'),
        ('Export customs clearance', 'Origin charges', '04C'),
        ('Lift off charge', '', '06B'),
        ('BAF', '', '05B'),
        ('Marine insurance', '', '05C'),
        ('SMK', '', '06A'),
        ('Seal', '', '06D'),
        ('Crane unloading at factory', '', '08A'),
    ]),
    (('Local', 'Boilermech, Subang', 'Butterworth, Penang'), [
        ('10T lorry Subang to Butterworth', '', '02B'),
        ('Transport charges', '', '02B'),
        ('40ft trailer', '', '02B'),
        ('Low loader', '', '02B'),
        ('Lorry crane delivery', '', '07E 02B'),
        ('Toll', '', '02B 02G'),
        ('Overnight charge', '', '02B 02G'),
        ('Waiting time', '', '02B 02G'),
        ('Fuel surcharge', '', '02H'),
        ('Extra drop', '', '02B 02G'),
        ('Mobile crane at site', '', '08A'),
        ('Unloading at site', '', '08A'),
        ('Forklift at factory', '', '03D 01B 03B'),
        ('Permit JPJ', '', '02B 02G 04C'),
        ('Escort', '', '02B 02G'),
        ('Return trip empty container', '', '02C 02B 02F'),
        ('Delivery to Butterworth', '', '02B'),
    ]),
    (('Export', 'Boilermech, Subang', 'Kuching, Sarawak'), [
        ('Coastal freight', '', '05A'),
        ('THC Port Klang', '', '04B'),
        ('THC Kuching', 'Destination charges - Kuching', '06B'),
        ('Local charges Kuching', 'Destination charges', '06B 06F'),
        ('Haulage to Westport', '', '02D'),
        ('Delivery to site Kuching', 'Destination charges', '07D 07A'),
        ('Trucking Kuching port to mill', '', '07D 07A'),
        ('D/O fee', '', '06A'),
        ('B/L fee', '', '04A'),
        ('Forwarding at Kuching', 'Destination charges', '06C'),
        ('Customs K3', '', '04C'),
        ('Barge freight', '', '05A'),
        ('Jetty charges', '', '04B 06B'),
        ('Barge ramp charges', '', '04B 06B'),
    ]),
]
def one(meta, desc, sec='', supplier='Alex Forwarding', records=(), **x):
    rec = {'supplier': supplier, 'lines': [{'id': 1, 'description': desc, 'code': '', 'quoteRowId': 'q', **x}], 'quoteFeeOptions': [{'id': 'q', 'description': x.get('row', ''), 'section': sec}]}
    return J.suggest(rec, dict(zip(('direction', 'origin', 'destination'), meta)), records)[1]


for meta, fees in JOBS:
    for desc, sec, want in fees:
        got = one(meta, desc, sec)
        check(f'{meta[0]}: {desc}', got['code'] in want.split() and got['why'], (want, got))

EX, IM, LO = JOBS[0][0], JOBS[1][0], JOBS[2][0]
check('a service confirmed in the review is not touched', one(EX, 'Crane', code='08A', classificationVerified=True)['code'] == '08A')
check('nothing in the name: a guess that says so', one(EX, 'Sundry')['check'])
check('a crane, the place not said: to be checked', one(EX, 'Mobile crane 50T')['check'])
check('"Transportation charges": the fee of the job says where to', one(EX, 'Transportation charges', row='Lorry port to site')['code'] == '07D')
# filed before
old = lambda code, sup='Alex Forwarding Sdn Bhd', **x: {'description': 'Handling fee 40HC', 'supplier': sup, 'code': code, 'origin': EX[1], 'dest': EX[2], **x}   # noqa: E731
check('filed the same way before by this supplier', one(EX, 'Handling fee 20ft', records=[old('04C')])['code'] == '04C')
check('… of other suppliers only when three agree', one(EX, 'Handling fee', records=[old('04C', 'Beta')] * 2)['code'] == '04B' and one(EX, 'Handling fee', records=[old('04C', 'Beta'), old('04C', 'Gamma'), old('04C', 'Delta')])['code'] == '04C')
check('… not across an export and an import', one(IM, 'Handling fee', records=[old('04C')] * 5)['code'] == '06B')
check('to the other end of the trip only on good grounds', one(EX, 'Handling fee', records=[old('06B')])['code'] == '04B')
check('… a service a person chose instead of the one suggested is followed at once', one(EX, 'Handling fee', records=[old('04B'), old('04B'), old('06B', suggestedCode='04B', createdAt='2027')])['code'] == '06B')
check('… and "Destination" in the name stays at arrival', one(EX, 'Destination handling fee', records=[{**old('04B'), 'description': 'Destination handling fee'}])['code'] == '06B')
# a scan without a job
scan = {'invoices': [{'supplier': 'Alex', 'origin': 'Shanghai, China', 'dest': 'Port Klang', 'fees': [{'description': 'THC', 'code': '04B'}, {'description': 'K1 declaration', 'code': '04C', 'confirmed': True}]}, {'supplier': 'Alex', 'fees': [{'description': 'Sundry', 'code': '04C'}]}]}
J.apply_scan(scan)
check('Invoice Intelligence: the route on the paper stands for the job; what a person confirmed stays', scan['invoices'][0]['fees'][0]['code'] == '06B' and scan['invoices'][0]['fees'][1]['code'] == '04C' and scan['invoices'][1]['fees'][0]['code'] == '04C', scan)
print(f'test_v1d29_journey: {P} passed, 0 failed')
