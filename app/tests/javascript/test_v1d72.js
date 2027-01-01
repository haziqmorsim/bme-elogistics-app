/* 1D72 (asked) · the box for the reason a manager sends a job or an invoice back: what has to change is clicked, whom it is about, a few words; it stands at the top as
   a list, and whoever changed it answers in the same way. Synthetic data only. */
const fs = require('fs'), path = require('path');
const W = path.join(__dirname, '..', '..', 'web'), read = f => fs.readFileSync(path.join(W, f), 'utf8');
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : typeof i === 'string' ? i : JSON.stringify(i)).slice(0, 700)); } };
const B = require(path.join(W, 'bm_sendback.js')), txt = h => h.replace(/<[^>]+>/g, ' ').replace(/&amp;/g, '&').replace(/\s+/g, ' ').trim();

// the text that is kept: a reason on each line, whom it is about, then the words
const t = B.textOf({ reasons: ['Price is too high', 'A fee is missing'], about: ['Beta Shipping Example Sdn Bhd'], words: '  Ask for  RM 3,450 again.\nAdd the fumigation. ' });
check('a line for each reason, then the words', t === 'Price is too high\nA fee is missing\nAbout: Beta Shipping Example Sdn Bhd\nAsk for RM 3,450 again.\nAdd the fumigation.', t);
let p = B.partsOf(t); check('and back again', p.list.length === 3 && p.words === 'Ask for RM 3,450 again.\nAdd the fumigation.', p);
check('only words, as it was written before', B.partsOf('Another haulier has to be added').list.length === 0 && B.partsOf('Another haulier has to be added').words === 'Another haulier has to be added');
check('nothing clicked, nothing written: nothing', B.textOf({ reasons: [], words: '  ' }) === '' && B.listHtml('') === '');
check('a word like a reason inside the words stays there', B.partsOf('Please look again.\nA fee is missing').list.length === 0, B.partsOf('Please look again.\nA fee is missing'));
const h = B.listHtml('Price is too high\nAbout: <b>X</b>\n<img src=x onerror=1>'); check('nothing that was typed becomes part of the page', !/<img|<b>/.test(h) && /&lt;img/.test(h) && /class="a"/.test(h), h);
const n = B.note({ title: 'Sent back by Max Manager', at: '2027-01-01T12:00:00Z', reason: t }); check('who, when and what at the top', /Sent back by Max Manager 1 Jan 2027, \d\d:\d\d Price is too high A fee is missing About: Beta Shipping/.test(txt(n)), txt(n));
check('no date: no "Invalid Date"', !/Invalid/.test(B.note({ title: 'Sent back', at: 'x', reason: 'A fee is missing' })) && B.when('') === '');
for (const [k, L] of [['job', B.JOB], ['invoice', B.INVOICE], ['job, changed', B.DONE.job], ['invoice, changed', B.DONE.invoice]]) check(`the reasons for ${k}: each once, long enough to be kept, short enough for a button`, new Set(L).size === L.length && L.every(x => x.length >= 10 && x.length <= 36), L);
check('no reason is the same in two lists', new Set([...B.JOB, ...B.INVOICE, ...B.DONE.job, ...B.DONE.invoice]).size === B.JOB.length + B.INVOICE.length + B.DONE.job.length + B.DONE.invoice.length);

// the box itself
const js = read('bm_sendback.js'), css = read('bm_sendback.css');
check('it stands in the page that is looked at, with the letters of the page', /window\.parent/.test(js) && /bm_sendback\\\.css/.test(js) && /showModal/.test(js));
check('what was typed is there again when the box is closed by mistake', /KEEP\.set/.test(js) && /KEEP\.delete/.test(js));
check('what goes with an approval that is taken back is read first', js.indexOf('class="bsb-warn"') < js.indexOf('id="bsbR"') && js.indexOf('class="bsb-warn"') > 0);
check('what is missing is said beside the buttons, always in sight', js.indexOf('id="bsbE"') > js.indexOf('<footer>') && /\.bsb footer \[hidden\]\{display:none\}/.test(css));
check('sent once, also when it is clicked twice', /if \(S\.busy\) return; const text/.test(js) && /inert = true/.test(js));
check('a phone has one reason on a line', /@media\(max-width:620px\)[\s\S]*grid-template-columns:minmax\(0,1fr\)/.test(css));
check('no blur, no plain black', !/blur\(|rgba\(0,\s*0,\s*0/.test(css));

// a job
const wh = read('quotation_workbench.html'), wj = read('quotation_workbench.js');
check('the job has one button, the reason is asked in the box', /id="returnPrepare"[^>]*>Send back</.test(wh) && /id="cooReturnReason"[^>]*hidden|hidden[^>]*id="cooReturnReason"|type="hidden"[^>]*id="cooReturnReason"/.test(wh) && !/Send Back for Revision/.test(wh), (wh.match(/<[^>]*id="cooReturnReason"[^>]*>/) || [''])[0]);
check('both buttons open it', /#returnPrepare'\)\.onclick=askBack/.test(wj) && /#cooSendBack'\)\.onclick=askBack/.test(wj));
check('whoever changed it says what was changed when it goes to the manager again', /sendManager'\)\.onclick=\(\)=>sentBackNow\(\)\?askAgain\(\):workflowAction\('to_manager'\)/.test(wj) && /id="qxAgain"/.test(wj));
check('the script and the look are loaded', /bm_sendback\.js/.test(wh) && /bm_sendback\.css/.test(wh));
// an invoice
const vh = read('invoice_verification.html'), vj = read('invoice_verification.js');
check('the same box for an invoice', /bm_sendback\.js/.test(vh) && /bm_sendback\.css/.test(vh) && /function vxAskBack/.test(vj) && /function vxAskAgain/.test(vj) && /BMSendBack\.back\(/.test(vj) && /BMSendBack\.again\(/.test(vj));
check('no Chinese in what users see', !/[\u3400-\u9fff]/.test(js + css));

// the price of a whole kind of fee, typed over after the supplier came down: with one fee in it, it is the price of that fee
global.window = global.window || globalThis; require(path.join(W, 'kind_history.js')); const KH = globalThis.BMKindHistory || global.window.BMKindHistory;
const bid = (rate, ...parts) => ({ rate: String(rate), qty: '1', uom: 'LOT', quote: { src: 'qr', per: 'LOT', parts } }), OF = { d: 'Ocean freight 40HC', a: 5100, r: 2550, q: 2, u: 'CONT' }, BF = { d: 'BAF', a: 300, r: 150, q: 2, u: 'CONT' }, one = L => L.map(p => [p.name, p.qty, p.rate, p.amount]);
check('5,100.00 lowered to 4,900.00 is 2 x 2,450.00', JSON.stringify(one(KH.partsOf(bid(4900, OF)))) === '[["Ocean freight 40HC",2,2450,4900]]', KH.partsOf(bid(4900, OF)));
check('two fees in it: which one came down is not known', KH.partsOf(bid(5200, OF, BF)).length === 0 && KH.partsOf(bid(5400, OF, BF)).length === 2);

console.log(`1D72 (sent back): ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
