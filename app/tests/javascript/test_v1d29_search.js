/* 1D29 — the search: a word typed wrong is read as the word it stands nearest to (and said so), never a number by guess, never a word that a
   record has; the × on a chip takes out what was typed. Run: node tests/javascript/test_v1d29_search.js */
const S=require('../../web/bm_smart_search.js');
let ok=0,bad=0;const t=(n,c,x)=>{if(c)ok++;else{bad++;console.log('FAIL',n,x===undefined?'':JSON.stringify(x))}};
const R=[['Subang','Jakarta, Indonesia','PB0950 Omega Lines Ocean freight 40HC'],['Subang','Surabaya, Indonesia','PB0911 Alpha Forwarding haulage'],['Shanghai, China','Port Klang','J2612-04 Gamma Logistics customs clearance'],
  ['Johor Bahru','Penang','ST7123 Zeta Transport 10T lorry']].map(x=>({origin:x[0],destination:x[1],date:'2026-12-01',text:[x[2]]}));
const go=q=>{const r=S.filter(R,q,x=>x,{own:'quote',today:'2026-12-28'});return {to:r.rows.map(x=>x.destination.split(',')[0]).join('|'),mended:(r.P.mended||[]).map(x=>x[1]).join(' '),P:r.P}};
// [typed, where the records found go to, what the words were read as]
for(const [q,to,m] of [
  ['jakata','Jakarta','jakarta'],['surbaya','Surabaya','surabaya'],['surbay','Surabaya','surabaya'],['subang to jakata','Jakarta','jakarta'],['shangai to klang','Port Klang','shanghai'],
  ['to penng','Penang','penang'],['from chna','Port Klang','china'],['johor baru','Penang','bahru'],['indonsia','Jakarta|Surabaya','indonesia'],
  ['frieght','Jakarta','freight'],['ocaen fright jakrta','Jakarta','ocean freight jakarta'],['haulge surabaya','Surabaya','haulage'],['omga lines','Jakarta','omega'],['gama logistic','Port Klang','gamma'],
  ['pb950','Jakarta','pb0950'],['PB-950','Jakarta','pb0950'],
  // typed right: nothing is changed
  ['jakarta','Jakarta',''],['PB0950','Jakarta',''],['PB 950','Jakarta',''],['10 ton','Penang',''],['subang to surabaya','Surabaya',''],['kindly omega','Jakarta',''],
  // a number is never guessed; a word near to nothing stays as it is
  ['PB0951','',''],['J2612-05','',''],['xyzzy','',''],['blahblah','',''],['omega blahblah','Jakarta','']]){const r=go(q);t(q+' finds '+(to||'nothing'),r.to===to,r.to);t(q+' read as '+(m||'typed'),r.mended===m,r.mended)}
{const r=go('subang to jakata');t('the route says the right place',r.P.parts[0].label==='Subang → Jakarta',r.P.parts);t('× takes out what was typed',S.without('subang to jakata',r.P.parts[0])==='',S.without('subang to jakata',r.P.parts[0]))}
{const r=go('omga 40hc');t('× of the words',S.without('omga 40hc',r.P.parts.find(x=>x.kind==='words')).trim()==='',r.P.parts)}
t('said in the chips',/Read as <b>jakarta<\/b>/.test(S.chips(go('jakata').P,0)),S.chips(go('jakata').P,0));
t('nothing said when typed right',!/Read as/.test(S.chips(go('subang to jakarta').P,0)||''));
t('no records: no guess',!(S.filter([],'jakata',x=>x,{}).P.mended||[]).length);
t('names near each other',S.nearWord('wrk','work')&&S.nearWord('orders','order')&&!S.nearWord('data','date1')&&!S.nearWord('ab','ac'));
console.log(`test_v1d29_search: ${ok} passed, ${bad} failed`);process.exit(bad?1:0);
