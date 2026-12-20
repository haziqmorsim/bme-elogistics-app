// V1C·14: the intro as one bright miniature world (bm3d_diorama.js). 1C90: that film was replaced by a new opening
// (bm3d_opening.js, checked in test_v1c90_opening.js); what V1C·14 added to the engine is still checked here, and that
// the old map is no longer loaded.
const fs=require('fs'),assert=require('assert');
const R=__dirname+'/../../';const read=f=>fs.readFileSync((['','web/','backend/','data/'].map(d=>R+d+f).find(p=>fs.existsSync(p))||R+f),'utf8');   // files live in web/, backend/, data/
let n=0;const ok=(c,m)=>{assert(c,m);n++};
ok(fs.readdirSync(R+'web').filter(f=>f.endsWith('.html')).every(f=>!/bm3d_diorama\.js/.test(read(f))),'1C90: the miniature map is retired — no page loads it (the opening is bm3d_opening.js; a copy left in an older folder is never used)');

// ── engine additions
{const src=read('bm3d.js');
 ok(/float cells\(vec2 p,float t\)/.test(src)&&/uCells,uCellS/.test(src)&&/for\(int y=-1;y<=1;y\+\+\)\{for\(int x=-1;x<=1;x\+\+\)/.test(src),'water: light cells with constant loop bounds');
 ok(/uniform float[^;]*uAo;/.test(src)&&/if\(uAo>0\.0\)\{base\*=1\.0-uAo/.test(src),'clay look: soft darkening at the foot of walls');
 ok(/generateMipmap/.test(src)&&/EXT_texture_filter_anisotropic/.test(src)&&/m\.mip&&pot\(m\.tex\.width\)/.test(src),'printed signs stay sharp at an angle (mipmaps for power-of-two pictures)')}

// ── the intro: the new opening, the older dusk film only as the fallback
{const js=read('bm_intro.js');
 ok(/B\.cine&&B\.cine\.opening\)\{s\.world=B\.cine\.opening\(eng,\{theme:th\}\)/.test(js)&&/B\.cine\?B\.cine\.logistics/.test(js),'the intro plays the new opening; the older dusk film stays the fallback');
 ok(/labelLayer:s\.el\.querySelector\('\.bmi-labels'\)/.test(js)&&/class="bmi-labels"/.test(js),'pins and callouts have their own layer')}

// ── fresh files
{const idx=read('index.html');const i1=idx.indexOf('bm3d.js?v='),i2=idx.search(/bm3d_opening\.js\?v=1C(?:9\d)/);
 ok(i1>0&&i2>i1,'the opening loads after the engine it uses');
 ok(/bm_intro\.js\?v=1C(?:1[4-9]|[2-9]\d)\b/.test(idx)&&/bm_intro\.css\?v=1C(?:1[4-9]|[2-9]\d)\b/.test(idx)&&/bm3d\.js\?v=1C(?:1[4-9]|[2-9]\d)\b/.test(idx),'fresh intro and engine files');
 ok(/第 14 版（1C14）/.test(read('../docs/CHANGELOG_zh.txt')),'README explains round 14')}

console.log(`V1C14 JS TESTS: ${n} passed, 0 failed`);
