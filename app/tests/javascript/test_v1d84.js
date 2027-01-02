// 1D84 · the SST of a job goes along when a price of a quotation changes, goes away or comes back; several fees in one price can be taken over with their new figures
const fs = require('fs'), path = require('path'); let passed = 0, failed = 0;
const check = (n, ok, info) => { if (ok) passed++; else { failed++; console.log('FAIL', n, info === undefined ? '' : JSON.stringify(info).slice(0, 700)); } };
const web = f => path.join(__dirname, '../../web', f), read = f => fs.readFileSync(web(f), 'utf8'), F = require(web('sst_follow.js')), L = require(web('quote_links.js'));
const pctIn = q => q.sst == null ? null : { pct: q.sst, mix: q.sstMix || 0 }, q = (sst, rate, mix) => ({ src: 'qr', id: 'x', rate, sst, ...(mix ? { sstMix: mix } : {}) });
const job = (sst, bids, o) => ({ suppliers: [{ id: 'a', sstAmount: sst, ...o }], sections: [{ rows: bids.map((b, i) => ({ id: 'r' + i, bids: { a: { qty: '1', fx: '1', uom: 'LOT', ...b } } })) }] });
const zero = new Set(), step = (d, go) => { const was = F.snap(d); go(d.sections[0].rows.map(r => r.bids.a), d); const R = F.follow(was, d, pctIn, zero); for (const x of R) { x.s.sstAmount = String(x.now); if (x.now) zero.delete('a'); else zero.add('a'); } return R; }, sst = d => d.suppliers[0].sstAmount;
// freight without SST, port with 8 %: 5,000 + 1,600 → RM 128
{ const d = job('128', [{ rate: '5000', quote: q(0, 5000) }, { rate: '1600', quote: q(8, 1600) }]);
  step(d, b => { b[0].rate = '4900'; }); check('a fee without SST: the SST stays', sst(d) === '128', sst(d));
  const R = step(d, b => { b[1].rate = '1800'; }); check('a fee with SST: RM 16 more', sst(d) === '144', sst(d)); check('and the amount it is charged on', R[0].base === 1800 && R[0].was === 128, R);
  step(d, b => { b[1].qty = '2'; }); check('the quantity, too', sst(d) === '288'); step(d, b => { b[1].notApplicable = true; }); check('not for this supplier: no SST', sst(d) === '0');
  step(d, b => { b[1].notApplicable = false; b[1].qty = '1'; }); check('and back again', sst(d) === '144'); step(d, (b, x) => { x.sections[0].rows.pop(); }); check('the fee is deleted', sst(d) === '0'); }
{ const d = job('120', [{ rate: '5000', quote: q(0, 5000) }, { rate: '1600', quote: q(8, 1600) }]); step(d, b => { b[1].rate = '1800'; }); check('an SST typed by hand stays as it is', sst(d) === '120'); }
{ const d = job('128', [{ rate: '5000', quote: q(0, 5000) }, { rate: '1600', quote: q(8, 1600) }]); step(d, (b, x) => { b[1].rate = '1800'; x.suppliers[0].sstAmount = '150'; }); check('changed in the same step: not touched again', sst(d) === '150'); }
{ const d = job('', [{ rate: '1600', quote: q(8, 1600) }]); step(d, b => { b[0].rate = '1800'; }); check('no SST amount in the job: nothing is put in', sst(d) === ''); }
{ const d = job('0', [{ rate: '1600', quote: q(8, 1600) }]); zero.clear(); step(d, b => { b[0].rate = '1800'; }); check('an SST of 0 that somebody typed stays 0', sst(d) === '0'); }
// a discount that took its SST off: 1,600 at 8 % less 100 at 8 %
{ const d = job('120', [{ rate: '5000', quote: q(0, 5000) }, { rate: '1600', quote: q(8, 1600) }], { discount: '100' }); step(d, b => { b[1].rate = '1800'; }); check('with a discount', sst(d) === '136', sst(d)); }
// a fee typed by hand says nothing about its SST
{ const d = job('128', [{ rate: '1600', quote: q(8, 1600) }, { rate: '200' }]); step(d, b => { b[1].rate = '300'; }); check('a fee typed by hand does not change it', sst(d) === '128'); step(d, b => { b[0].rate = '800'; }); check('and the others still do', sst(d) === '64'); }
{ const d = job('128', [{ rate: '1600', quote: q(8, 1600) }]); step(d, b => { delete b[0].quote; }); check('a price that loses its quotation, such as rows put together: the SST stays', sst(d) === '128'); }
// THC 800 with SST and a seal of 200 without it in one price
{ const k = F.ofParts([{ a: 800, s: 8 }, { a: 200, s: 0 }]); check('two kinds in one price', Math.abs(k.pct - 6.4) < 1e-9 && k.mix === 8, k); check('one that does not say it: nothing is known', F.ofParts([{ a: 800, s: 8 }, { a: 200 }]) === null && F.ofParts([]) === null); check('all alike', F.ofParts([{ a: 1, s: 6 }, { a: 2, s: 6 }]).mix === 0);
  const d = job('64', [{ rate: '1000', quote: q(6.4, 1000, 8) }]); step(d, b => { b[0].rate = '1100'; }); check('another total typed over it: which fee it is, nobody said, so the SST stays', sst(d) === '64'); step(d, b => { b[0].qty = '2'; }); check('two of them: twice the SST of the quotation', sst(d) === '128');
  const e = job('64', [{ rate: '1000', quote: q(6.4, 1000, 8) }]), R = step(e, b => { const n = F.ofParts([{ a: 900, s: 8 }, { a: 200, s: 0 }]); b[0].rate = '1100'; Object.assign(b[0].quote, { rate: 1100, sst: n.pct, sstMix: n.mix }); }); check('the new figures of the quotation: exact', sst(e) === '72' && R[0].base === 900, [sst(e), R]); }
{ const price = b => b.notApplicable ? null : Number(String(b.rate).replace(/[^\d.]/g, '')) * b.qty * b.fx, d = job('225.76', [{ rate: 'USD 650', qty: '1', fx: '4.3415', quote: q(8, 650) }]), was = F.snap(d, price); d.sections[0].rows[0].bids.a.rate = 'USD 700'; const R = F.follow(was, d, pctIn, zero, price); check('a price in US dollars', R.length === 1 && R[0].now === 243.12, R); }
// the box above the table: a price of several fees
{ const line = (type, rate, uom, o) => ({ type, rate, uom, ...o }), rec = lines => [{ id: 'R1', recordNo: 'Q2701-01', supplier: 'Alpha', origin: 'A', destination: 'B', state: 'Valid', lines }], P = [{ d: 'B/L fee', a: 150, r: 150, q: 1, u: 'BL', s: 8 }, { d: 'THC', a: 1600, r: 800, q: 2, u: 'CONT', s: 8 }];
  const doc = (o, b) => ({ meta: { project: 'PB0981' }, suppliers: [{ id: 'a', name: 'Alpha' }], sections: [{ rows: [{ id: 'r', name: 'Port', bids: { a: { rate: '1750', qty: '1', ...b, quote: { src: 'qr', id: 'R1', lineId: '', rate: 1750, ref: 'Q2701-01', parts: P, ...o } } } }] }] }), see = (lines, o, b) => L.check(doc(o, b), rec(lines), { paperId: v => v })[0];
  const same = [line('B/L fee', 150, 'BL'), line('THC', 800, 'CONT')]; check('nothing changed: nothing is said', !see(same));
  let x = see([line('B/L fee', 150, 'BL'), line('THC', 850, 'CONT')]); check('a fee costs more: the new total and its fees', x && x.kind === 'parts' && x.now === 1850 && x.next.length === 2 && x.next[1].a === 1700 && x.next[1].r === 850 && x.next[1].s === 8, x);
  check('"kept" from before this version still counts', !see([line('B/L fee', 150, 'BL'), line('THC', 850, 'CONT')], { kept: 'parts||THC:850' }));
  x = see([line('THC', 800, 'CONT')]); check('a fee is gone: the rest', x.now === 1600 && x.next.length === 1 && x.parts[0].now === null, x);
  x = see([line('B/L fee', 150, 'BL'), line('THC', 850, 'CONT')], {}, { rate: '1700' }); check('somebody typed another total: it is said, and no sum is offered', x && x.now === undefined && !x.next, x);
  x = see([line('B/L fee', 150, 'BL'), line('THC', 1650, 'LOT')]); check('charged in another way now: no sum either', x && x.now === undefined, x);
  x = see([line('B/L fee', 150, 'BL'), line('THC', 850, 'CONT'), line('Surcharge', 10, '%')], { rate: 1925, parts: [...P, { d: 'Surcharge', a: 175, r: 175, q: 1, u: '%', s: 8 }] }, { rate: '1925' }); check('a surcharge in % stands in it: no sum is offered', x && x.now === undefined, x);
  const off = { parts: [P[1]], rate: 1600, off: [P[0]] }; x = see(same, off, { rate: '1600' }); check('deleted there, taken out here, put back there: said, with the total', x && x.now === 1750 && x.parts[0].was === null && x.parts[0].now === 150, x); check('still deleted: nothing is said', !see([line('THC', 800, 'CONT')], off, { rate: '1600' })); }
// the page
const wb = read('quotation_workbench.js'), html = read('quotation_workbench.html'), pick = read('job_lorry_pick.js');
check('the page has the file, before the job itself', html.indexOf('sst_follow.js') > 0 && html.indexOf('sst_follow.js') < html.indexOf('quotation_workbench.js?')); check('every change of a job goes through it', /function changed\(\)\{if\(cantEdit\(\)\)return;sstAlong\(\);/.test(wb));
check('a new job keeps the SST with each price', /lorries:1,sst:l\.sst\?sstR\(r\):0,/.test(pick) && /s:row\.line\.sst\?sstR\(r\):0\}/.test(pick)); check('Map supplier quote, too', /tax=\{sst:l\.sst\?qaSst:0\}/.test(wb) && /\{s:x\.l\.sst\?qaSst:0\}/.test(wb));
check('the new total can be taken with one click', /x\.now>0\?`<button type="button" data-qlink="\$\{i\}" data-do="use">/.test(wb)); check('English only', !/[\u3400-\u9fff]/.test(read('sst_follow.js') + read('quote_links.js')));
console.log(`test_v1d84: ${passed} passed, ${failed} failed`); process.exit(failed ? 1 : 0);
