/* 1D61 (asked): one layout for every job; the older list ("Quotes for this route") is never on the page and nothing hidden goes into a job; what is saved in Quote Data is there at once */
'use strict';
const fs = require('fs'), path = require('path'), W = path.join(__dirname, '../../web/'), read = f => fs.readFileSync(W + f, 'utf8'); let n = 0; const ok = (v, m) => { n++; if (!v) { console.error('FAIL', n, m || ''); process.exit(1); } };
const wb = read('quotation_workbench.js'), lp = read('job_lorry_pick.js'), qr = read('quote_records.js');
ok(!/Quotes for this route/.test(wb) && /id="qsLq" hidden/.test(wb) && /data-shut="1"/.test(wb), 'the older list is not drawn'); ok(!/box\.hidden=!on/.test(wb));
ok(/function only\(ids\)/.test(lp) && /LP\.only\(st\.ids\)/.test(wb) && /LP\.only\(\[\]\)/.test(wb), 'what the table does not show is not in the job'); ok(/S\.host\.dataset\.shut\?\[\]:/.test(lp));
ok(/function findShow\(/.test(wb) && /Find another quotation/.test(wb) && !/Another quotation, or other fees|Another lorry, or another quotation/.test(wb));
ok(/localStorage\.setItem\('bm\.qr\.changed'/.test(qr) && /e\.key==='bm\.qr\.changed'/.test(wb) && /qrRead\(\);QS\.typed/.test(wb), 'read again when Quote Data saved something and when the window opens');
ok(/QS\.via=\[\];QS\.viaFor=undefined/.test(wb), 'a new job begins without the stops of the last one'); ok(/also has \$\{f\.also/.test(wb));
// the search: every word, the valid ones first
const src = /function search\(text,ok\)\{[^\n]*\}/.exec(lp)[0], recs = [{ id: 1, supplier: 'Vega', destination: 'Jakarta', state: 'Expired' }, { id: 2, supplier: 'Vega', destination: 'Jakarta', state: 'Valid' }, { id: 3, supplier: 'Vega', destination: 'Kulim', state: 'Valid' }, { id: 4, supplier: 'Vega', destination: 'Jakarta', state: 'Withdrawn' }];
const search = new Function('S', 'recText', 'priced', 'newest', src + ';return search')({ data: { records: recs } }, r => [r.supplier, r.destination], r => ({ r }), (a, b) => (a.r.state === 'Expired') - (b.r.state === 'Expired'));
ok(search('jakarta VEGA').map(x => x.r.id).join() === '2,1'); ok(!search('').length && !search('vega penang').length); ok(search('vega', r => r.id !== 2).map(x => x.r.id).join() === '3,1');
console.log('V1D61 TESTS: ' + n + ' passed');
