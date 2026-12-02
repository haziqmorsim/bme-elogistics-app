// V1C22: road km for land fees — place names cleaned for the map search, only road legs measured, a sea crossing
// is not a road, the browser saves what it looked up. Synthetic places and amounts; network calls are stubbed.
const assert=require('assert');const fs=require('fs');
let n=0;const ok=(c,m)=>{assert(c,m);n++;};
const calls=[];let saved=[];
global.window={};global.document={documentElement:{},addEventListener(){},querySelectorAll:()=>[]};
global.MutationObserver=class{observe(){}};
const answers={geo:{},route:null};
global.fetch=async(url,opt={})=>{calls.push(url);
 if(url==='/api/road-km'&&(!opt.method||opt.method==='GET'))return {ok:true,json:async()=>({routes:[]})};
 if(url==='/api/road-km'){saved=saved.concat(JSON.parse(opt.body).routes);return {ok:true,json:async()=>({ok:true})};}
 if(url==='/api/auth/me')return {ok:true,json:async()=>({csrf:'t'})};
 if(url.includes('nominatim')){const q=decodeURIComponent(url.split('q=')[1]);const hit=answers.geo[q];return {ok:true,json:async()=>hit?[{lat:String(hit[0]),lon:String(hit[1]),display_name:q}]:[]};}
 if(url.includes('project-osrm')){return {ok:true,json:async()=>answers.route};}
 throw Error('unexpected '+url);};
global.setTimeout=(f)=>{f();return 0;};
eval(fs.readFileSync(__dirname+'/../../web/road_km.js','utf8'));
const K=window.BMRoadKm;
ok(K.place('Gamalux Oils Sdn Bhd (ADDRESS NOT PRINTED)')==='GAMALUX OILS SDN BHD','"(ADDRESS NOT PRINTED)" is not part of the place');
ok(K.pairKey('Subang','subang ')==='','same place both ends: no distance');
ok(K.pairKey('A Town','B Town')==='A TOWN>B TOWN','pair key');
ok(K.isRoadFee({code:'02G',origin:'A',dest:'B'})&&K.isRoadFee({code:'07A',origin:'A',dest:'B'}),'origin trucking and destination delivery are road legs');
ok(!K.isRoadFee({code:'05A',origin:'A',dest:'B'})&&!K.isRoadFee({code:'04B',origin:'A',dest:'B'}),'sea freight and port fees are not');
ok(K.queries('BOILERMECH, SUBANG, SELANGOR, MALAYSIA')[0].q.startsWith('Taman Perindustrian Subang'),'the factory is searched by its industrial estate');
ok(K.queries('PORT KELANG')[0].q==='Port Klang, Selangor, Malaysia','Port Kelang spelling');
ok(K.queries('Kampung Baru, Sepang')[0].q==='Kampung Baru, Sepang, Malaysia','no country written: Malaysia first, then shorter names');
ok(K.queries('Alpha Works, Kota Kinabalu, Sabah').some(x=>x.q==='Kota Kinabalu, Sabah'),'a name the map does not know falls back to the town');
(async()=>{
 answers.geo={'Alpha Town, Malaysia':[3.0,101.5],'Beta Town, Malaysia':[3.2,101.7]};answers.route={code:'Ok',routes:[{distance:41234,duration:2700}]};
 const r=await K.lookup('Alpha Town','Beta Town');
 ok(r.status==='ok'&&r.km===41.2&&r.minutes===45,'road km from the route, rounded to 0.1 km');
 ok(saved.length===1&&saved[0].status==='ok'&&saved[0].originQuery==='Alpha Town, Malaysia','the result is saved for everybody');
 const again=calls.length;await K.lookup('Alpha Town','Beta Town');ok(calls.length===again,'a route is looked up only once');
 answers.geo={'Gamma Port, Malaysia':[3.0,101.4],'Delta Isle, Malaysia':[5.9,116.0]};answers.route={code:'NoRoute'};
 const sea=await K.lookup('Gamma Port','Delta Isle');ok(sea.status==='no_road'&&sea.km==null,'a sea crossing has no road km');
 answers.geo={'Eps, Malaysia':[3.0,101.4],'Zeta, Malaysia':[3.01,101.41]};answers.route={code:'Ok',routes:[{distance:500000,duration:9}]};
 const detour=await K.lookup('Eps','Zeta');ok(detour.status==='no_road','a road 4× longer than the straight line is not believed');
 answers.geo={};const lost=await K.lookup('Nowhere Place','Other Nowhere');ok(lost.status==='not_found','a place the map cannot find is said so');
 const html=K.describe({status:'ok',km:50,originQuery:'x',destQuery:'y'},1000);ok(/RM 20\.00 per km/.test(html),'RM per km = NET ÷ km');
 ok(/typed/i.test(K.describe({status:'manual',km:50,confirmed:1},100)),'a typed distance says so');
 ok(/sea crossing/.test(K.describe({status:'no_road'},100)),'no road says why');
 ok(JSON.stringify(K.roadLeg({code:'02D',origin:'Factory X',dest:'Far Port',sourceFrom:'Near Port'}))==='["Factory X","Near Port"]','JS road leg = Python road leg (origin trucking)');
 ok(JSON.stringify(K.roadLeg({code:'07A',origin:'Factory X',dest:'Site Y',sourceTo:'Arrival Port'}))==='["Arrival Port","Site Y"]','JS road leg (delivery)');
 ok(K.queries('BSB DOOR (Subang)')[0].q.startsWith('Taman Perindustrian Subang'),'BSB = the factory');
 {const q=K.queries('ALPHA MILL SDN BHD, LOT NO.29, BLOCK 10, 97000 BINTULU, SARAWAK').map(x=>x.q);
  ok(!q.some(x=>/LOT|BLOCK/.test(x))&&q.includes('97000 BINTULU, SARAWAK'),'lot / block numbers dropped, postcode + town tried');}
 ok(K.portFor('ALPHA MILL, 97000 BINTULU, SARAWAK')==='Bintulu Port, Sarawak, Malaysia'&&K.portFor('Kilang Y, Kuantan, Pahang')==='Kuantan Port, Pahang, Malaysia'&&K.portFor('BSB DOOR (Subang)').startsWith('Port Klang'),'the port of a lorry leg across the sea');
 {const n=calls.length;answers.route={code:'Ok',routes:[{distance:12300,duration:900}]};answers.geo={'97000 OMEGA, SARAWAK':[3.19,113.06]};
  const r=await K.lookup('Bintulu Port, Sarawak, Malaysia','OMEGA MILL, 97000 OMEGA, SARAWAK');
  ok(r.status==='ok'&&r.km===12.3&&r.originQuery==='Bintulu Port'&&!calls.slice(n).some(u=>u.includes('nominatim')&&u.includes('Bintulu%20Port')),'a known port uses its gate, not a place search');}
 let threw=false;try{await K.confirmKm('A','B',0);}catch(e){threw=/km/.test(e.message);}ok(threw,'a typed distance must be a real km');
 console.log(`V1C22 ROAD KM JS TESTS: ${n} passed, 0 failed`);
})().catch(e=>{console.log('FAIL',e.message);process.exit(1);});
