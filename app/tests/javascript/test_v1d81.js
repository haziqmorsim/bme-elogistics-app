/* 1D81 · a PDF with many pages: the invoice in it is found, the rest is left alone; and the check is simple: what is left to do, the fees, one button.
   Synthetic data only. */
const fs = require('fs'), path = require('path'), vm = require('vm'), W = path.join(__dirname, '..', '..', 'web');
const web = f => fs.readFileSync(path.join(W, f), 'utf8');
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : JSON.stringify(i)).slice(0, 700)); } };
const iv = web('invoice_verification.js'), html = web('invoice_verification.html'), css = web('bm_verification_v132.css');
const cut = (a, b) => { const i = iv.indexOf(a), j = iv.indexOf(b, i + 1); return i < 0 || j < 0 ? '' : iv.slice(i, j); };

(async () => {
  // ── on the cloud: look at the pages in groups, choose, then read only those ─────────────────────────────────
  const calls = [], answer = o => new Response(JSON.stringify(o), { status: 200, headers: { 'Content-Type': 'application/json' } });
  let running = 0, most = 0, failOnce = true;
  const server = async (url, init = {}) => {
    const u = new URL(url, 'https://example.test/'), b = typeof init.body === 'string' && init.body[0] === '{' ? JSON.parse(init.body) : {}; calls.push([u.pathname.split('/').pop(), b.pages || b.page || null]);
    if (u.pathname === '/api/upload/mode') return answer({ hosted: true, parallelPages: 3, batchPages: 2 });
    if (/source$/.test(u.pathname)) return answer({ ref: 'r', pages: [], look: Array.from({ length: 17 }, (_, i) => i + 2), pageCount: 18, sourceFile: 'papers.pdf' });   // page 1 has words of its own: known already
    if (/look$/.test(u.pathname)) { running++; most = Math.max(most, running); await new Promise(r => setTimeout(r, 15)); running--; if (failOnce) { failOnce = false; return new Response('{"error":"busy"}', { status: 503 }); } return answer({ done: b.pages.length }); }
    if (/choose$/.test(u.pathname)) return answer({ pages: [5, 6, 11] });
    if (/pages$/.test(u.pathname)) return answer({ pages: b.pages.map(page => ({ page })) });
    if (/state$/.test(u.pathname)) return answer({ done: 0 });
    return answer({ invoices: [{ invoiceRef: 'INV-1' }] });
  };
  const win = { fetch: server }, seen = [];
  const box = { window: win, location: { href: 'https://example.test/verification', origin: 'https://example.test' }, document: { addEventListener() {} }, addEventListener() {}, URL, Headers, Response, Request, Blob, FormData, ArrayBuffer, URLSearchParams, setInterval, clearInterval, setTimeout, console, Promise, Error, JSON, Math, Object, String, Number };
  win.addEventListener = () => {}; vm.createContext(box); vm.runInContext(web('bm_big_upload.js'), box);
  const watch = setInterval(async () => { const p = await (await win.fetch('/api/scan/progress?job=j1')).json(); if (p.stage) seen.push(`${p.stage} ${p.page}/${p.pages}`); }, 6);
  const out = await (await win.fetch('/api/invoice-verification/scan', { method: 'POST', body: 'x'.repeat(50), headers: { 'X-Scan-Job': 'j1' } })).json();
  clearInterval(watch);
  const names = calls.map(c => c[0]).filter(n => n !== 'progress' && n !== 'state'), looks = calls.filter(c => c[0] === 'look').map(c => c[1]);
  check('the pages are looked at in groups of five, each page once (a group that failed is asked again)', looks.length === 5 && [...new Set(looks.flat())].length === 17 && looks.every(l => l.length <= 5), looks);
  check('… several groups at the same time', most === 3, most);
  check('… then the pages of the invoices are chosen, and only those are read', names.indexOf('choose') > names.lastIndexOf('look') && calls.filter(c => c[0] === 'pages').map(c => c[1]).flat().join() === '5,6,11' && names[names.length - 1] === 'finish', names);
  check('… and the page can say how far it is', seen.some(x => /^looking \d+\/18$/.test(x)) && out.invoices.length === 1, [...new Set(seen)]);

  // ── what the page says about it ───────────────────────────────────────────────────────────────────────
  const last = {}, sb = { esc: x => String(x ?? ''), E: () => last, vxLook: l => { last.look = l; }, vxTop: () => {} };
  vm.createContext(sb); vm.runInContext(cut('const vxPagesOf=', '// 1D21: several invoices in one PDF') + cut('function vxOthersHtml(', 'async function vxManyOpen(') + cut('const VX_PAPER=', '/** what was read comes to the top of the window') + ';this.pages=vxPagesOf;this.words=vxPageWords;this.others=vxOthersHtml;this.none=vxNoInvoice', sb);
  check('the page is said as it is in the uploaded PDF, also when the invoice keeps a PDF of its own', sb.words({ pages: [1], sourcePages: [11, 12, 13] }) === 'page 11' && sb.words({ pages: [1, 2] }) === 'pages 1, 2' && sb.words({ pages: [1, 2, 3], sourcePages: [7, 8, 9, 10] }) === 'pages 7 to 9' && sb.words({}) === '');
  sb.none({ found: { of: 6, papers: { 1: 'QUOTATION', 2: 'QUOTATION', 3: 'DELIVERY ORDER', 4: 'DELIVERY NOTE', 5: 'PURCHASE ORDER' } }, invoices: [] });
  check('no invoice: what is in the PDF instead, and a field for its page', /No invoice in this PDF/.test(last.innerHTML) && /It has 2 pages of a quotation, 2 pages of a delivery order, 1 page of a purchase order and 1 other page\./.test(last.innerHTML) && /id="vxPageNo"/.test(last.innerHTML) && /Choose another file/.test(last.innerHTML), last.innerHTML);
  sb.none({ found: { of: 1, papers: {} }, invoices: [] }); check('… a photo that is no invoice has no page to choose', /No invoice in this file/.test(last.innerHTML) && !/vxPageNo/.test(last.innerHTML) && /Nothing on it reads like an invoice/.test(last.innerHTML));
  check('an invoice made out to somebody else is left out, and that is said', /Left out: page 14, an invoice made out to another company\./.test(sb.others({ found: { others: [14], left: 0 } })) && sb.others({ found: { others: [], left: 0 } }) === '' && sb.others({}) === '');

  // ── simple: one thing at a time ─────────────────────────────────────────────────────────────────────
  const start = html.slice(html.indexOf('<aside'), html.indexOf('</aside>'));
  check('the scan tab starts with the place to drop the invoice, nothing to fill in', /id="pdf" type="file" multiple/.test(start) && /\.layout\[data-look="start"\] \.vx-forjob/.test(css) && /class="vx-twice"/.test(start) && !/<label[^>]*>[^<]*Pages to scan/.test(start), start.slice(0, 300));
  check('a tab that leads nowhere is not shown', /data-step="compare" aria-selected="false" hidden>/.test(html) && /open\.hidden=!state\.record/.test(iv));
  const wf = cut('function vxWorkflowHtml(', '/* 1D72 (asked)');
  check('the check says only what is left to do, and its button does the next thing', /need\(noReason,/.test(wf) && /need\(proof,/.test(wf) && /need\(seen,/.test(wf) && /noReason\?'Explain the next fee':unexplained\|\|!seen\?'Add the next delivery order':'Look at the next delivery order'/.test(wf) && /Nothing is left to do here/.test(wf));
  check('whoever decides: a delivery order to look at is not an open point that needs a note', /look1=\(rec\.lines\|\|\[\]\)\.filter/.test(wf) && /stuck=trip-look1/.test(wf) && /Look at the delivery order of <b>1<\/b> of them/.test(wf));
  const side = cut('function showSide(', 'E(\'bmDetailSide\').onclick=');
  check('the delivery order stands in the panel, one click says it is the right one', /data-proof-approve':'data-proof-ok'/.test(side) && /<iframe title="Delivery order"/.test(side) && /evidenceVerified:true\}\)/.test(iv) && /overrideNote:'Delivery order opened and checked'/.test(iv));
  check('… shown only to who can act on it, and not once it was looked at', /lookAt=!approved&&study\.transport&&doc&&!r\.evidenceVerified&&\(userCanExplain\|\|decides&&onlySeen\)/.test(side));
  const pf = cut('const proofForm=', '\n'), sv = cut('async function saveSideProof(', '\n}\n');
  check('a delivery order added by hand: choosing the file is enough, then it is shown; no box to tick', /<b>Choose the file<\/b>/.test(pf) && !/type="checkbox"(?! class="bm-proof-same")|Attach proof/.test(pf) && /if\(f&&e\.target\.files\[0\]\)saveSideProof\(f\)/.test(iv) && /evidenceVerified:false/.test(sv) && /Look at it, then press the blue button/.test(sv));
  check('everything else of a fee is folded', ['pdf', 'ai', 'past', 'more'].every(k => side.includes(`fold('${k}'`)), side.match(/fold\('\w+'/g));
  check('nothing is left of the old screens', !/vx-qcard|vx-queue|bm-donut|bm-stepper|bm-dash-brief|workflowPanel/.test(iv + html) && !/\.vx-qcard|\.bm-donut|\.bm-stepper|\.bm-dash-brief/.test(css));
  // a part of the quantity reads as what it is in the list
  const pb = { fmtMoney: n => Number(n).toFixed(2) }; vm.createContext(pb); vm.runInContext(cut('function vxPart(', '// V164C: AI findings') + ';this.part=vxPart', pb);
  const L = { id: 'a', quantity: 1, uom: 'TRIP', netRM: 700, quoteRowId: 'q', reasonAuto: true }, Q = { id: 'q', qty: 2, uom: 'TRIP', total: 1400, unitRateRM: 700 };
  const part = pb.part(L, Q); check('one trip of two: compared with the price of one', part && part.say === '1 of 2 TRIP' && Number(part.total) === 700 && !pb.part({ ...L, reasonAuto: false }, Q) && !pb.part(L, null), part);
  check('English only', ![iv, html, css, web('bm_big_upload.js')].some(s => /[\u3400-\u9fff]/.test(s)));
  console.log(`1D81: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
})().catch(e => { console.log('FAIL', e.stack); process.exit(1); });
