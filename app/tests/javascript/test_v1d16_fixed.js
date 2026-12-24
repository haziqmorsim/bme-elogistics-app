/* 1D16 · how many of a fixed price a job has. Run: node tests/javascript/test_v1d16_fixed.js */
const C=require('path').join(__dirname,'..','..','web','fixed_price_calc.js');const X=require(C);let n=0,bad=0;const ok=(name,c,i)=>{n++;if(!c){bad++;console.log('FAIL',name,JSON.stringify(i))}};
const J={plan:[{qty:'2',type:'40HC'},{qty:'1',type:'20GP DG'},{qty:'3',type:'40ft trailer'},{qty:'',type:'40GP'}],cbm:'1,030.5',weight:'12,000'};const q=(u,j)=>X.quantity(u,j||J);
ok('40ft containers, not trailers',q('40FT').qty==='2',q('40FT'));ok('20ft with DG',q('20FT').qty==='1');ok('every container',q('CONT').qty==='3');
ok('the wrong size is asked',q('45FT').qty===''&&q('45FT').none===true);ok('no equipment yet',q('40FT',{}).qty===''&&!q('40FT',{}).none);
ok('cases are asked',q('CASE').qty===''&&/How many cases/.test(q('CASE').ask));ok('cases of the packing list',q('CASE',{packages:12,packingList:'A'}).qty==='12');
ok('CBM, tonne, W/M',q('CBM').qty==='1030.5'&&q('TON').qty==='12'&&q('RT').qty==='1030.5');ok('trip',q('TRIP').qty==='1'&&q('TRIP',{trips:'4'}).qty==='4');ok('once a shipment',q('SHIPMENT').qty==='1');ok('an unknown unit is 1',q('CERTIFICATE').qty==='1');
const L=[{id:1,kind:'Fumigation',unit:'20FT'},{id:2,kind:'Fumigation',unit:'CASE'},{id:3,kind:'Fumigation',unit:'40FT'},{id:4,kind:'Insurance',unit:'SET'},{id:5,kind:'Fumigation',unit:'40FT',expired:true}];
ok('what fits first',X.forJob(L,'Fumigation',{plan:[{qty:'1',type:'40GP'}]}).map(x=>x.id).join()==='3,2,1,5',X.forJob(L,'Fumigation',{plan:[{qty:'1',type:'40GP'}]}).map(x=>x.id));
ok('words',X.words('40FT')==='40ft container'&&X.words('CERTIFICATE')==='certificate');
// the forwarders' own fees in the comparison
const Q=require(require('path').join(__dirname,'..','..','web','quote_aligner.js'));const QAE=Q.assign?Q:globalThis.BMQuoteAligner;
const D={suppliers:[{id:'a',name:'Alpha Forwarding Example Sdn Bhd'},{id:'b',name:'Beta Forwarding Example'}],sections:[{id:'s',name:'Documentation / B/L / EDI',rows:[
 {id:'r1',name:'Document fee',bids:{a:{rate:'',qty:'1',uom:'SET'},b:{rate:'90',qty:'1',uom:'SET'}}},{id:'r2',name:'Seal fee',bids:{a:{rate:'15',qty:'2',uom:'CONT'}}},{id:'r3',name:'THC 40HC',bids:{a:{rate:'',qty:'2',uom:'40HC'}}}]}]};
const F=(id,sup,name,rate,unit,o)=>({id,kind:'Forwarder fee',supplier:sup,name,rate,unit,...o});
const PL=[F(1,'ALPHA FORWARDING EXAMPLE','Documentation fee',80,'SET'),F(2,'Alpha Forwarding Example','Seal fee',15,'SEAL'),F(3,'Alpha Forwarding Example','THC',500,'40FT'),F(4,'Alpha Forwarding Example','THC',400,'20FT'),
 F(5,'Beta Forwarding Example','Document fee',95,'SET'),F(6,'Beta Forwarding Example','EDI fee',35,'B/L'),F(7,'Gamma Example','EDI fee',35,'B/L'),F(8,'Beta Forwarding Example','Seal fee',9,'SEAL',{expired:true}),{...F(9,'Beta Forwarding Example','Fumigation',9,'SET'),kind:'Fumigation'}];
const P=X.forwarderPlan(PL,D,()=>({plan:[{qty:'2',type:'40HC'}]}),QAE),by=i=>P.find(x=>x.price.id===i)||{};
ok('the empty fee is filled',by(1).state==='fill'&&by(1).rowId==='r1'&&by(1).sid==='a'&&by(1).qty==='1',by(1));ok('the same price',by(2).state==='same',by(2));
ok('40ft fills the 40HC line, its unit kept',by(3).state==='fill'&&by(3).rowId==='r3'&&by(3).uom==='40HC'&&by(3).qty==='2',by(3));ok('20ft: not in this job',by(4).state==='other',by(4));
ok('another price is said, not replaced',by(5).state==='differs'&&by(5).has==='RM 90',by(5));ok('a fee not there is new',by(6).state==='new'&&by(6).qty==='1',by(6));
ok('not another supplier, an ended price or fumigation',P.length===6,P.map(x=>x.price.id));ok('suppliers',X.sameSupplier('Alpha Forwarding','ALPHA FORWARDING SDN. BHD.')&&!X.sameSupplier('Alpha','Alphonse')&&!X.sameSupplier('','A'));
console.log(`v1d16_fixed: ${n-bad} of ${n} passed`);process.exit(bad?1:0);
