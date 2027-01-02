"""V136A regression checks: OCR label clean-up, re-classification and AI quotation pick helpers.
Run: python RUN_ALL_TESTS.py   (no database needed)"""
import invoice_scanner as sc
import invoice_verification as iv
ok=fail=0
def check(name,cond,detail=''):
    global ok,fail
    if cond:ok+=1;print('PASS',name)
    else:fail+=1;print('FAIL',name,detail)
P=sc.polish_ocr_fee_label
check('1-tonne lorry with i/l misread',P('TRANSPORTATION CHARGES - iTON Va LORRY')=='TRANSPORTATION CHARGES - 1 TON LORRY',P('TRANSPORTATION CHARGES - iTON Va LORRY'))
check('glued abbreviation EDI CHARGES',P('EDICHARGES')=='EDI CHARGES')
check('SURCHARGES stays intact',P('LOW SULPHUR SURCHARGES')=='LOW SULPHUR SURCHARGES')
check('DISCHARGES stays intact',P('DISCHARGES')=='DISCHARGES')
check('uppercase BY kept',P('TRANSPORTATION CHARGES - 10 TON BY LORRY')=='TRANSPORTATION CHARGES - 10 TON BY LORRY')
check('1TON spaced',P('1TON LORRY')=='1 TON LORRY')
check('EDI classified after clean-up',sc.suggest_code('EDI CHARGES')[0]=='04A')
e=sc.detect_equipment('TRANSPORTATION CHARGES - 1 TON LORRY')
check('1 TON detected as tonnage',e and '1T' in (e.get('tonnage') or []),e)
check('supplier short code beats long name',iv._supplier_name_score('COMPLETE LOGISTIC SPECIALISTS','CLS','CLS')==1.0)
check('legal name matches',iv._supplier_name_score('COMPLETE LOGISTIC SPECIALISTS','','COMPLETE LOGISTIC SPECIALISTS SDN BHD')>=.8)
check('unrelated supplier low',iv._supplier_name_score('FM GLOBAL LOGISTICS','FM GLOBAL','CNC FREIGHT SERVICES')<.5)
# V136B — same fee written differently: meaning first, identical amount as tie-breaker / proof
def Q(i,d,t,qty=1,uom='UNIT'):return {'id':i,'description':d,'total':t,'qty':qty,'uom':uom,'rate':t/qty,'tonnage':'','container':'','lengthFt':''}
def L(d,n,qty=1,uom='UNIT'):return {'description':d,'netRM':n,'quantity':qty,'uom':uom}
def M(lines,qs):
    r=iv.proposed_matches(lines,qs);return {i:q['id'] for i,(s,q) in r.items()}
fm=[Q('of','Ocean Freight from PKLG to POD',335,1,'W/M'),Q('cmc','Container Maintenance Chargers',1,1,'W/M'),Q('inl','Haulage to Westport',200,1,'SHP'),Q('bl','B/L Fee',50,1,'SHP')]
for f in (1,1.08,.9):
    got=M([L('DOMESTIC FREIGHT - LCL',round(335*f,2),1,'W/M'),L('CMC',round(1*f,2),1,'W/M'),L('INLAND CHARGES',round(200*f,2),1,'SHP'),L('BILL OF LADING',round(50*f,2),1,'SHP')],fm)
    check(f'FM Global labels map to reworded quote (price x{f})',got=={0:'of',1:'cmc',2:'inl',3:'bl'},got)
got=M([L('DISBURSEMENT (POB) : LOCAL CHARGES AMASS INTERNATIONAL',583),L('TRANSPORTATION CHARGES - 1 TON LORRY',260)],[Q('lc','Local charges at POL (disbursement)',583),Q('tr','1 tonner lorry Westport to Subang',250),Q('t10','10 ton lorry Subang to Westport',500)])
check('CLS local charges + 1 ton lorry (price changed) matched',got=={0:'lc',1:'tr'},got)
check('same amount, different fee never matched',M([L('Bill of Lading',50,1,'SET')],[Q('d','Documentation Fee',50,1,'SET')])=={})
check('same amount, two candidates = no guess',M([L('Mystery charge',80)],[Q('a','Seal',80),Q('b','Gate in',80)])=={})
check('trailer is not a lorry',iv.match_score('Transportation by trailer','Transport 10 ton lorry')<.7)
got=M([L('Agency fee',120),L('Handling',75)],[Q('x','Port agency charges',120),Q('h','Handling charges',75)])
check('unknown wording proved by unique amount',got=={0:'x',1:'h'},got)
T='TRANSPORTATION CHARGES BY TRAILER'
got=M([L(T,5850),L(T,3250),L(T,3250)],[Q('a',T,5850),Q('b',T,3250),Q('c',T,2600)])
check('repeated trailer trips: equal amounts pair, last pair is a price variance',got=={0:'a',1:'b',2:'c'},got)
check('two identical invoice rows, one quoted row: one is it, the other is one too many (1D85)',M([L('CMC',1),L('CMC',1)],[Q('a','CMC',1)])=={0:'a'})
check('two rows of the same fee at two prices, one quoted row: no guess',M([L('CMC',1.2),L('CMC',.9)],[Q('a','CMC',1)])=={})

print(f'\nV136A PYTHON TESTS: {ok} passed, {fail} failed')
raise SystemExit(1 if fail else 0)
