/* 1C38: From / To suggestions (web/bm_places.js + bm_places_data.js). The place list is public data; no company data. */
const path=require('path'),fs=require('fs'),vm=require('vm');
let passed=0,failed=0;
const check=(name,ok,detail)=>{if(ok)passed++;else{failed++;console.log('FAIL',name,detail===undefined?'':JSON.stringify(detail))}};
const web=f=>fs.readFileSync(path.join(__dirname,'..','..','web',f),'utf8');
const store={};
const ctx={console,setTimeout,clearTimeout,URLSearchParams,
  localStorage:{getItem:k=>store[k]??null,setItem:(k,v)=>{store[k]=String(v)}},
  document:{currentScript:null,head:{append(){}},addEventListener(){},documentElement:{getAttribute:()=>'light'}},addEventListener(){},innerHeight:800,innerWidth:1200};
ctx.window=ctx;vm.createContext(ctx);
vm.runInContext(web('bm_places_data.js'),ctx);vm.runInContext(web('bm_places.js'),ctx);
const P=ctx.BMPlaces;
(async()=>{
  const names=async q=>(await P.search(q,8)).map(x=>x.name);
  check('subang → Subang Jaya first',(await names('subang'))[0]==='Subang Jaya',await names('subang'));
  check('shah → Shah Alam',(await names('shah'))[0]==='Shah Alam');
  check('jb → Johor Bahru',(await names('jb'))[0]==='Johor Bahru',await names('jb'));
  check('port klang finds the town and the terminals',(await names('port klang')).filter(n=>/Klang/.test(n)).length>=2,await names('port klang'));
  check('ports first when asked for a port',(await P.search('port',2)).every(x=>x.kind==='p'),await names('port'));
  check('pelepas → PTP',(await names('pelepas'))[0]==='Port of Tanjung Pelepas');
  check('tanjong / tanjung spelt either way',(await names('tanjong pelepas'))[0]==='Port of Tanjung Pelepas');
  check('kemaman → Cukai (its town)',(await names('kemaman')).includes('Cukai'),await names('kemaman'));
  const pc=await P.search('47500',3);
  check('postcode 47500 → Subang Jaya',pc[0]&&pc[0].name==='Subang Jaya'&&/47500/.test(pc[0].area),pc);
  check('Singapore places are there',(await P.search('woodlands',3)).some(x=>/Singapore/.test(x.area)));
  check('every place has a position',ctx.BM_PLACES_DATA.p.every(r=>r[1]>-2&&r[1]<12&&r[2]>98&&r[2]<120));
  const r=await P.resolve('Boilermech, Subang');
  check('the default From is known',r&&r.matched==='Subang Jaya'&&Math.abs(r.lat-3.05)<0.1,r);
  check('a free text that names no place is not guessed',await P.resolve('Example Customer Mill Site')===null);
  check('distance formats',P.fmtKm(329.81)==='330 km'&&P.fmtKm(12.34)==='12.3 km'&&P.fmtDur(375)==='6 h 15 min'&&P.fmtDur(40)==='40 min');
  check('trip kind for the boss',P.band({km:30,lorryMin:50}).k==='local'&&P.band({km:330,lorryMin:380}).k==='day'&&P.band({km:800,lorryMin:900}).k==='haul');
  const card=P.routeCard({km:329.8,straightKm:286.1,carMin:237,lorryMin:308,line:[[1.49,103.74],[2.2,102.5],[3.14,101.69]],source:'Road distance · OSRM'},{lat:1.49,lon:103.74},{lat:3.14,lon:101.69});
  check('card shows distance, return, time, arrival and map',/330 km/.test(card)&&/660 km/.test(card)&&/Return trip/.test(card)&&/5 h 8 min/.test(card)&&/1:08 pm/.test(card)&&/basemaps\.cartocdn\.com/.test(card)&&/tile\.openstreetmap\.org/.test(card)&&/OpenStreetMap contributors/.test(card));
  check('Google Maps check link with both positions',/google\.com\/maps\/dir\/\?api=1&amp;origin=1\.49,103\.74&amp;destination=3\.14,101\.69|google\.com\/maps\/dir\/\?api=1&origin=1\.49,103\.74&destination=3\.14,101\.69/.test(card),card.slice(0,300));
  check('A and B named on the map',/>A<\/text>/.test(card)&&/>B<\/text>/.test(card));
  const nr=P.routeCard({noRoad:true,straightKm:1600,source:'No road between Peninsular Malaysia and Borneo — sea freight needed'},{lat:3,lon:101},{lat:1.5,lon:110.3});
  check('no road is said, not a distance',/No road/.test(nr)&&!/Return trip/.test(nr));
  console.log(`V1C38 PLACES TESTS: ${passed} passed, ${failed} failed`);
  process.exit(failed?1:0);
})();
