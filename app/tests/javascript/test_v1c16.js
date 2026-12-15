// V1C·16: no gray or black left in the dark theme (stylesheets and the pages' own styles), the Journey stage as a
// bright day in the light theme, the Approvals bell, the package view full screen.
const fs=require('fs'),path=require('path'),assert=require('assert');
const R=path.join(__dirname,'..','..')+'/';const read=f=>fs.readFileSync((['','web/','backend/','data/'].map(d=>R+d+f).find(p=>fs.existsSync(p))||R+f),'utf8');   // files live in web/, backend/, data/
let n=0;const ok=(c,m)=>{assert(c,m);n++};

// ── colours: stylesheets and the <style> blocks / style="" of every page
{const hls=(r,g,b)=>{r/=255;g/=255;b/=255;const mx=Math.max(r,g,b),mn=Math.min(r,g,b),l=(mx+mn)/2;let s=0;if(mx!==mn){const d=mx-mn;s=l>.5?d/(2-mx-mn):d/(mx+mn)}return {l,s}};
 const gray=[],black=[];let seen=0;
 const scan=(f,t)=>{t=t.replace(/\/\*[\s\S]*?\*\//g,'');
  const test=(r,g,b,raw)=>{const {l,s}=hls(r,g,b);seen++;if(s<.14&&l>.012&&l<.63)gray.push(f+': '+raw)};
  for(const m of t.matchAll(/(?<![\w&])#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b(?![0-9a-fA-F])/g)){let h=m[1];if(h.length===3)h=[...h].map(c=>c+c).join('');test(parseInt(h.slice(0,2),16),parseInt(h.slice(2,4),16),parseInt(h.slice(4,6),16),m[0])}
  for(const m of t.matchAll(/rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/g)){if(+m[1]===0&&+m[2]===0&&+m[3]===0)black.push(f+': '+m[0]);else test(+m[1],+m[2],+m[3],m[0])}};
 for(const f of fs.readdirSync(R+'web')){
  if(f.endsWith('.css'))scan(f,read(f));
  else if(f.endsWith('.html')){const t=read(f);for(const m of t.matchAll(/<style[^>]*>([\s\S]*?)<\/style>/g))scan(f,m[1]);for(const m of t.matchAll(/style="([^"]*)"/g))scan(f,m[1])}}
 ok(seen>2000,'every stylesheet and page style read ('+seen+' colours)');
 ok(gray.length===0,'no neutral gray in any stylesheet or page style: '+gray.slice(0,6).join(', '));
 ok(black.length===0,'no plain black overlay (rgba(0,0,0,…)) — a navy shade instead: '+black.slice(0,6).join(', '))}

// ── Journey: dusk in the dark theme, a bright day in the light theme
{const W=read('bm3d_world.js'),J=read('journey_flow3d.js'),C=read('journey_flow3d.css');
 ok(/cineDay:\{/.test(W)&&/day:true/.test(W),'a daylight version of the islands exists');
 ok(/function themeName\(\)\{return document\.documentElement\.dataset\.theme==='light'\?'light':'dark'\}/.test(J),'the stage follows the app theme');
 ok(/W\.themes\.cineDay:W\.themes\.cine/.test(J)&&/stars:0/.test(J),'light theme: the day sky and sea; dark theme: the dusk');
 ok(/bm-stage-light/.test(J)&&!/bm-stage-light body main/.test(C),'the light overlays apply (the old selector that never matched is fixed)');
 ok(/body\.bm-stage-light #bmAttention \.bma-i\{background:rgba\(255,255,255/.test(C),'“Needs attention” is white on the day stage');
 ok(/stageClass\(\);if\(eng\)buildWorld\(\)/.test(J),'switching the theme rebuilds the stage')}

// ── the Approvals bell
{const B=read('bm_notify.js'),S=read('bm_notify_sent.js'),C=read('bm_notify.css');
 ok(/\/api\/notifications/.test(B)&&/Mark all read/.test(B)&&/(45000|90000|180000)/.test(B),'the bell lists, marks read and follows new steps');
 ok(/\.bmn-n\[hidden\],\.bmn-panel\[hidden\]\{display:none!important\}/.test(C),'a closed panel and a zero count stay hidden');
 ok(/BM_NOTIFY_REFRESH/.test(S)&&/BM_NOTIFY_REFRESH/.test(B),'a step sent in a frame refreshes the bell at once');
 ok(/Send them an e-mail now/.test(S)&&/n\.mailto/.test(S),'without e-mail on the server, a ready e-mail draft is offered');
 ok(/esc\(n\.mailto\)/.test(S)&&/esc\(r\.name\)/.test(S),'names and links are escaped')}

// ── the package view: full screen, a toolbar that wraps, the whole figure in the picture
{const Bd=read('packing_board.js'),P3=read('packing_3d.js'),C=read('packing_page.css');
 ok(/data-fs aria-pressed="false"/.test(Bd)&&/function fullscreen\(on\)/.test(Bd)&&/requestFullscreen/.test(Bd),'a full-screen button');
 ok(/fullscreenchange/.test(Bd)&&/e\.key==='Escape'/.test(Bd),'Esc (or leaving the browser full screen) closes it');
 ok(/\.pkb-stage\.pkb-full\{position:fixed!important;inset:0/.test(C),'without the browser full screen it fills the window');
 ok(/\.pkb-views\{right:10px;flex-wrap:wrap/.test(C),'the view buttons wrap on a narrow stage instead of running off');
 ok(/L\+\(show\.person\?1\.3:0\)/.test(P3)&&/Math\.atan\(Math\.tan\(hf\)\*asp\)/.test(P3),'the camera keeps the 1.75 m figure and fits the narrower side');
 ok(/refit\(\)\{/.test(P3)&&/viewer\.refit\(\)/.test(Bd),'entering or leaving full screen frames the package again');
 ok(/class="pkb-ttl" title=/.test(Bd)&&/-webkit-line-clamp:2/.test(C),'the full package name: two lines, all of it on hover')}

// ── tokens and README
{const idx=read('index.html'),qh=read('quotation_packing_list.html'),v=read('packing_view.js');
 ok(/journey_flow3d\.js\?v=1C(?:1[6-9]|[2-9]\d)/.test(idx)&&/bm3d_world\.js\?v=1C(?:1[6-9]|[2-9]\d)/.test(idx)&&/journey_flow3d\.css\?v=1C(?:1[6-9]|[2-9]\d)/.test(idx),'the Journey files load fresh');
 const tok=new Set((qh.match(/packing_(?:page|fit|3d|board|shapes)\.(?:js|css)\?v=(\w+)/g)||[]).map(s=>s.split('=')[1]));
 ok(tok.size===1&&/^1C(?:1[6-9]|[2-9]\d)$/.test([...tok][0])&&/const V='1C(?:1[6-9]|[2-9]\d)'/.test(v),'the packing files share the fresh token');
 ok(/第 16 版（1C16）/.test(read('../docs/CHANGELOG_zh.txt'))&&/V1C 第 (1[6-9]|2\d) 版是 1C(1[6-9]|2\d)/.test(read('../docs/CHANGELOG_zh.txt')),'README explains round 16')}

console.log(`V1C16 JS TESTS: ${n} passed, 0 failed`);
