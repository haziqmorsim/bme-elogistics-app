"""Offline regression. Uses real business modules; no DB connection or OCR invocation."""
import sys,types,unittest
try: import psycopg
except ModuleNotFoundError:
    m=types.ModuleType('psycopg');m.IntegrityError=m.OperationalError=Exception;sys.modules['psycopg']=m
import invoice_verification as v
import cost_history as h
import quotation_price_history as qh

PAIRS=[('DOMESTIC FREIGHT - LCL','Ocean Freight - EX PKG TO LAHAD DATU',335,'W/M','CBM'),('INLAND CHARGES','Inland Charges to Gamalux',200,'SHP','TRIP'),('THC RATE INCREASE','THC Rate Increase',8,'W/M','CBM'),('CMC','Container Maintenance Chargers',1,'W/M','CBM'),('FREIGHT RATE SURCHARGE','Freight rate surcharge',12,'W/M','CBM'),('LOW SULPHUR SURCHARGE','LSF',53,'W/M','CBM'),('RATE RESTORATION','Rate Restoration (RR)',15,'W/M','CBM'),('BILL OF LADING','Bill of Lading',50,'SHP','SET')]
def quote(name,amt,uom,i):return {'id':str(i),'name':name,'bids':{'FM':{'rate':str(amt),'qty':1,'uom':uom}}}
def invoice(name,amt,uom):return {'description':name,'netRM':amt,'quantity':1,'uom':uom}
class Test(unittest.TestCase):
 def test_pb0818(self):
    doc={'sections':[{'rows':[quote(b,c,e,i) for i,(a,b,c,d,e) in enumerate(PAIRS)]}]}
    rows=v.preview({'fees':[invoice(a,c,d) for a,b,c,d,e in PAIRS]},doc,'FM')
    self.assertEqual([r['quoteRowId'] for r in rows],list(map(str,range(8))))
    self.assertEqual(sum(r['netRM'] for r in rows),674)
    for r in rows:
        self.assertFalse(set(r['flags']) & {'UNMATCHED_FEE','PRICE_VARIANCE','UOM_MISMATCH','LOW_CONFIDENCE_QUOTE_MATCH'},r)
 def test_pb0818_summary(self):
    rows=[quote(b,c,e,i) for i,(a,b,c,d,e) in enumerate(PAIRS)]
    rows[2]['name']='THC'
    rows[1]['name']='Transportation to Gamalux Oils Lahad Datu'
    doc={'meta':{'project':'PB0818','destination':'Gamalux Oils Lahad Datu','date':'2026-10-30'},'suppliers':[{'id':'FM','name':'FM Global Logistics'}],'sections':[{'rows':rows}]}
    result=v.preview({'fees':[invoice(a,c,d) for a,b,c,d,e in PAIRS]},doc,'FM')
    self.assertEqual([r['quoteRowId'] for r in result],list(map(str,range(8))))
    self.assertEqual(v.quote_rows(doc,'FM')[2]['description'],'THC')
    self.assertTrue(v.quote_rows(doc,'FM')[2]['matchEvidence'])
    doc['meta']['project']='PB9999'
    self.assertFalse(v.preview({'fees':[invoice('THC Rate Increase',8,'W/M')]},doc,'FM')[0]['quoteRowId'])
 def test_equipment_dg(self):
    self.assertNotEqual(v.equipment_spec('20GP'),v.equipment_spec('20GPDG'))
    self.assertNotEqual(h.equipment_set('20GP'),h.equipment_set('20GPDG'))
    self.assertLess(v.match_score('THC 20GP','THC 20GPDG'),.7)
    self.assertLess(v.match_score('Detention','Demurrage'),.7)
 def test_unverified_not_actual(self):
    self.assertFalse(h.normalise_sources([{'basis':'UNVERIFIED','netRM':10,'quantity':1,'uom':'CBM'}]))
 def test_blank_bid(self):
    doc={'sections':[{'rows':[quote('THC',8,'CBM',1)]}]}
    doc['sections'][0]['rows'][0]['bids']['FM']['notApplicable']=True
    self.assertFalse(v.preview({'fees':[invoice('THC',8,'CBM')]},doc,'FM')[0]['quoteRowId'])
 def test_stage_note_not_ocr_error(self):
    q={'description':'THC Rate Increase','total':8,'qty':1,'uom':'CBM'}
    line={'description':'THC Rate Increase','netRM':8,'quantity':1,'uom':'W/M','ocrWarnings':['Confirm origin vs destination terminal before finalizing THC']}
    self.assertNotIn('OCR_REVIEW_REQUIRED',v.evaluate_fee(line,q))
    line['ocrWarnings'].append('Conflicting OCR amounts for same numbered fee; verify source PDF manually')
    self.assertIn('OCR_REVIEW_REQUIRED',v.evaluate_fee(line,q))
    self.assertIn('UOM_MISMATCH',v.evaluate_fee(dict(line,uom='KG'),q))
 def test_aliases(self):
    for a,b in [('CMC','Container Maintenance Charges'),('CMC','Container Maintenance Chargers'),('LSF','Low Sulphur Surcharge'),('LSS','Low Sulfur Surcharge'),('RR','Rate Restoration (RR)'),('THC rate increase','Terminal Handling Charges Rate Increase'),('B/L','Bill of Lading')]:
        with self.subTest(a=a,b=b):self.assertEqual(v.match_score(a,b),1)
 def test_distinct(self):
    for a,b in [('THC','THC Rate Increase'),('CMC','Ocean Freight'),('LSF','Freight Rate Surcharge'),('Bill of Lading','Documentation Fee'),('Transport 20T','Transport 40FT'),('Inland Charges','Ocean Freight')]:
        with self.subTest(a=a,b=b):self.assertLess(v.match_score(a,b),.7)
 def test_amount_not_identity(self):
    doc={'sections':[{'rows':[quote('Documentation Fee',50,'SET',1)]}]}
    self.assertFalse(v.preview({'fees':[invoice('Bill of Lading',50,'SET')]},doc,'FM')[0]['quoteRowId'])
 def test_price_variance(self):
    doc={'sections':[{'rows':[quote('CMC',1,'CBM',1)]}]}
    r=v.preview({'fees':[invoice('Container Maintenance Charges',2,'CBM')]},doc,'FM')[0]
    self.assertEqual(r['quoteRowId'],'1');self.assertIn('PRICE_VARIANCE',r['flags'])
 def test_no_duplicate(self):
    doc={'sections':[{'rows':[quote('CMC',1,'CBM',1)]}]}
    rows=v.preview({'fees':[invoice('CMC',1,'CBM')]*2},doc,'FM');self.assertEqual([bool(r['quoteRowId']) for r in rows],[True,False])   # 1D85: the same row twice: one is the fee of the job, the other is one too many
 def test_amount_helps_across_suppliers_but_not_across_fee_types(self):
    cases=[
        ('Warehouse Cargo Storage','Storage Cargo',112,'DAY'),
        ('Bunker Adjustment Factor','BAF',230,'40HC'),
        ('Delivery Order Fee','D/O',80,'SET'),
        ('Lift off','Lift-off Charges',75,'UNIT'),
        ('Custom Clearance Fee','Customs Clearance',110,'SET'),
        ('Terminal Handling Fees','THC',220,'20GP'),
    ]
    for name,label,net,uom in cases:
        with self.subTest(name=name):
            doc={'sections':[{'rows':[quote(label,net,uom,1),quote('Container Seal',net,uom,2)]}]}
            result=v.preview({'fees':[invoice(name,net,uom)]},doc,'FM')[0]
            self.assertEqual(result['quoteRowId'],'1')
    self.assertEqual(v.match_score('THC origin','THC destination'),0)
    self.assertEqual(v.match_score('Lift-on','Lift-off'),0)
 def test_reservation_is_independent_of_invoice_order(self):
    doc={'sections':[{'rows':[quote('THC Origin',220,'20GP',1),quote('THC Destination',230,'20GP',2)]}]}
    rows=[invoice('THC',230,'20GP'),invoice('THC Origin',220,'20GP')]
    for inputs in (rows,rows[::-1]):
        result=v.preview({'fees':inputs},doc,'FM')
        self.assertEqual({r['description']:r['quoteRowId'] for r in result},{'THC':'2','THC Origin':'1'})
 def test_same_amount_with_wrong_unit_or_tied_candidate(self):
    line=invoice('DOMESTIC FREIGHT - LCL',335,'W/M')
    self.assertFalse(v.preview({'fees':[line]},{'sections':[{'rows':[quote('Ocean Freight',335,'CBM',1),quote('Sea Freight',335,'CBM',2)]}]},'FM')[0]['quoteRowId'])
    # 1D85: the one freight of the job, by another unit: beside it, and the unit is shown as different
    r=v.preview({'fees':[line]},{'sections':[{'rows':[quote('Ocean Freight',335,'KG',1)]}]},'FM')[0]
    self.assertEqual(r['quoteRowId'],'1');self.assertIn('UOM_MISMATCH',r['flags'])
 def test_strict_history(self):
    base={'id':1,'basis':'ACTUAL','description':'CMC','netRM':1,'quantity':1,'uom':'CBM','invoiceRef':'A','invoiceDate':'2026-11-11','origin':'Port Klang','dest':'Lahad Datu','auditStatus':'LINE_VERIFIED','supplier':'FM'}
    rows=[base]+[dict(base,id=i,invoiceRef=str(i),**fields) for i,fields in enumerate([{'uom':'W/M'},{'dest':'Tawau'},{'auditStatus':'PENDING'},{'quantity':None},{'basis':'QUOTED'},{'description':'THC'},{'container':'40HC'},{'currency':'USD'},{'origin':'Lahad Datu','dest':'Port Klang'}],2)]
    d=h.search(h.normalise_sources(rows),fee='Container Maintenance Charges',origin='Port Klang',destination='Lahad Datu',uom='CBM',strict=True)
    self.assertEqual(d['count'],1);self.assertEqual(d['stats']['median'],1)
 def test_units(self):
    for a,b in [('KG','MT'),('DAY','HOUR'),('CBM','W/M'),('SET','TRIP'),('UNIT','CBM')]:self.assertNotEqual(h.strict_uom(a),h.strict_uom(b))
 def test_old_history(self):
    self.assertFalse(qh.name_match('THC','THC rate increase'));self.assertTrue(qh.name_match('CMC','Container Maintenance Chargers'))
if __name__=='__main__':unittest.main(verbosity=2)
