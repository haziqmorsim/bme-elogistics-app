// V1C·17: after an update every page loads every script and stylesheet fresh — a browser that kept an old copy
// (the gray theme seen after round 16) gets the new one, because every link carries a version and it changed.
const fs=require('fs'),path=require('path'),assert=require('assert');
const R=path.join(__dirname,'..','..')+'/';const read=f=>fs.readFileSync((['','web/','backend/','data/'].map(d=>R+d+f).find(p=>fs.existsSync(p))||R+f),'utf8');   // files live in web/, backend/, data/
let n=0;const ok=(c,m)=>{assert(c,m);n++};
const pages=fs.readdirSync(R+'web').filter(f=>f.endsWith('.html'));
const bare=[],refs=[];
for(const f of pages){const t=read(f);
 for(const m of t.matchAll(/(?:src|href)="\/?([\w./-]+\.(?:js|css))(\?[^"]*)?"/g)){refs.push(f+': '+m[1]);if(!m[2]||!/[?&]v=[\w.-]+/.test(m[2]))bare.push(f+': '+m[1])}}
ok(refs.length>100,'the pages load their files ('+refs.length+' links)');
ok(bare.length===0,'every script and stylesheet link carries a version: '+bare.slice(0,6).join(', '));
for(const f of ['features_and_themes.css','bm_v1c_design.css','journey_flow3d.css','operations_bundle.css','theme_mode.js'])
 ok(new RegExp(f.replace(/\./g,'\\.')+'\\?v=1C(?:1[7-9]|[2-9]\\d)').test(read('index.html')),'index.html loads a fresh '+f);
ok(/bm_buddy\.css\?v=1C(?:49|[5-9]\d)/.test(read('index.html'))&&/bm_buddy\.js\?v=1C(?:49|[5-9]\d)/.test(read('index.html')),'the assistant (Ollie) loads its files fresh');
ok(/const V='1C(?:1[7-9]|[2-9]\d)'/.test(read('packing_view.js')),'the packing page loads its files fresh');
ok(!/#6d748e/i.test(read('index.html')),'the last gray stage colour (Site Operations) is replaced');
ok(/第 17 版（1C17）/.test(read('../docs/CHANGELOG_zh.txt'))&&/V1C 第 (1[7-9]|2\d) 版是 1C(1[7-9]|2\d)/.test(read('../docs/CHANGELOG_zh.txt')),'README explains round 17');
console.log(`V1C17 JS TESTS: ${n} passed, 0 failed`);
