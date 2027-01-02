/* 1D77 · several invoices at once: the first one is checked, the others wait and come with one click. */
const fs = require('fs'), path = require('path'), vm = require('vm'), W = path.join(__dirname, '..', '..', 'web');
const web = f => fs.readFileSync(path.join(W, f), 'utf8');
let P = 0, F = 0; const check = (n, ok, i) => { if (ok) P++; else { F++; console.log('FAIL', n, '<-', String(i === undefined ? '' : JSON.stringify(i)).slice(0, 500)); } };
const iv = web('invoice_verification.js'), cut = (a, b) => { const i = iv.indexOf(a), j = iv.indexOf(b, i); return i < 0 || j < 0 ? '' : iv.slice(i, j); };
const code = cut('const vxFileOk=', "document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-vx-next]");
check('the piece is there', code.length > 1500, code.length);
const f = (name, size = 10) => ({ name, size, lastModified: 1 });
/** a small page: the file field, the list under it, the line above the page */
function page() {
  const log = [], mk = () => ({ hidden: true, innerHTML: '', className: '', id: '', setAttribute() {}, after(x) { els[x.id || x.className] = x; } });
  const els = {}, pdf = { files: [], closest: () => lab }, lab = mk(), hero = mk(), scan = { click: () => log.push('scan ' + pdf.files[0].name) };
  const state = { record: null, step: 'details', many: null, tried: false };
  const sb = { state, canScan: () => true, scanGate: () => {}, vxDropPick: () => { state.dropped = (state.dropped || 0) + 1; }, document: { createElement: mk, querySelector: q => q === 'header.vx-top' ? hero : els[q.replace(/^[.#]/, '')] || null }, E: id => id === 'pdf' ? pdf : id === 'scan' ? scan : els[id] || null,
    DataTransfer: function () { const a = []; this.items = { add: x => a.push(x) }; this.files = a; }, esc: x => String(x), msg: t => log.push(t),
    showSelectedPdf: () => { state.record = null; state.tried = false; state.file = pdf.files[0] || null; log.push('open ' + (pdf.files[0] ? pdf.files[0].name : '-')); sb.vxWaitShow(); } };
  vm.createContext(sb); vm.runInContext(code + ';this.vxTake=vxTake;this.vxNextFile=vxNextFile;this.vxWaitShow=vxWaitShow;this.vxManyLeft=vxManyLeft', sb);
  return { sb, state, log, pdf, els, names: () => state.waiting.map(x => x.name).join(), pick: (...a) => { pdf.files = a; sb.vxTake(a); }, list: () => els['vx-wait'] || mk(), bar: () => els.vxNextBar || mk() };
}
{ const p = page(); p.pick(f('A.pdf'));
  check('one file: it is read at once, nothing waits', p.log.join() === 'open A.pdf,scan A.pdf' && !p.state.waiting.length && p.list().hidden && p.bar().hidden, p.log);
  p.pick(f('B.pdf'));
  check('… another one takes its place', p.log.join() === 'open A.pdf,scan A.pdf,open B.pdf,scan B.pdf' && !p.state.waiting.length && p.pdf.files[0].name === 'B.pdf', p.log); }
{ const p = page(); p.pick(f('A.pdf'), f('B.pdf'), f('C.jpg'));
  check('three files: the first one is open, two wait', p.pdf.files.length === 1 && p.pdf.files[0].name === 'A.pdf' && p.names() === 'B.pdf,C.jpg' && p.state.total === 3, [p.names(), p.state.total]);
  check('… the list says which ones, the line above does not ask yet', /<b>2 more after this one<\/b>/.test(p.list().innerHTML) && /B\.pdf/.test(p.list().innerHTML) && p.bar().hidden, p.list().innerHTML);
  check('… and offers no way past the first one before it was read', !/data-vx-next/.test(p.list().innerHTML));
  p.pick(f('D.pdf'), f('B.pdf'));
  check('more files while one is open: they come after the others, each once, the open one stays', p.names() === 'B.pdf,C.jpg,D.pdf' && p.pdf.files[0].name === 'A.pdf' && p.state.total === 4 && /1 more invoice\(s\) after the others/.test(p.log[p.log.length - 1]), [p.names(), p.log]);
  p.pick(f('list.xlsx'));
  check('a file that is no invoice changes nothing', p.pdf.files[0].name === 'A.pdf' && p.names() === 'B.pdf,C.jpg,D.pdf' && /PDF, or a photo/.test(p.log[p.log.length - 1]), p.log);
  p.state.record = { id: 1 }; p.state.step = 'compare'; p.sb.vxWaitShow();
  check('the first one is saved: the line offers the next one by its name', !p.bar().hidden && /Next: B\.pdf/.test(p.bar().innerHTML) && /and 2 more after it/.test(p.bar().innerHTML) && /data-vx-next>Next invoice/.test(p.bar().innerHTML), p.bar().innerHTML);
  p.sb.vxNextFile();
  check('… one click opens it and reads it', p.log.slice(-2).join() === 'open B.pdf,scan B.pdf' && p.names() === 'C.jpg,D.pdf' && p.state.nth === 2 && p.state.total === 4, [p.log, p.state.nth]);
  check('… and the line is gone until it is saved', p.bar().hidden);
  p.state.tried = true; p.sb.vxWaitShow();
  check('… it was read: it can be skipped at the list, too', /Skip to the next file/.test(p.list().innerHTML));
  p.state.record = { id: 2 }; p.pick(f('E.pdf'));
  check('saved, and a new file chosen: that one comes first, the others still wait', p.pdf.files[0].name === 'E.pdf' && p.names() === 'C.jpg,D.pdf', p.names());
  p.state.record = { id: 3 }; p.sb.vxNextFile(); p.state.record = { id: 4 }; p.sb.vxNextFile(); p.state.record = { id: 5 }; p.sb.vxWaitShow();
  check('… the last one: nothing waits, no line', !p.state.waiting.length && p.bar().hidden && p.list().hidden); }
{ const p = page(); p.pick(f('notes.docx'), f('A.pdf'), f('B.pdf'));
  check('a wrong file among them is left out and said', p.pdf.files[0].name === 'A.pdf' && p.names() === 'B.pdf' && /1 other file\(s\) left out/.test(p.log[p.log.length - 1]), p.log); }
{ const p = page(); p.pick(f('A.pdf')); p.state.many = { x: { invoices: [1, 2, 3] }, done: new Set([0]) }; p.state.record = { id: 1 }; p.state.step = 'compare'; p.sb.vxWaitShow();
  check('a PDF with three invoices: after the first one the line leads to the other two', !p.bar().hidden && /2 more invoices in this PDF/.test(p.bar().innerHTML) && /data-vx-on>Next invoice/.test(p.bar().innerHTML), p.bar().innerHTML);
  p.state.many.done = new Set([0, 1, 2]); p.sb.vxWaitShow(); check('… all of them are done: no line', p.bar().hidden); }
{ const p = page(); p.state.record = { id: 'a' }; p.state.step = 'compare'; p.state.overview = { queue: [{ id: 'a', invoiceRef: 'INV-1' }, { id: 'b', invoiceRef: 'INV-2', quotationNumber: 'J2701-02', supplier: 'Alpha Example' }, { id: 'c', invoiceRef: 'INV-3' }] }; p.sb.vxWaitShow();
  check('this invoice is still being worked on: no line', p.bar().hidden);
  p.state.done = 'a'; p.sb.vxWaitShow();
  check('it is finished for this person: the next one of the own queue with one click', !p.bar().hidden && /Next: J2701-02 \u00b7 INV-2/.test(p.bar().innerHTML) && /Alpha Example, and 1 more after it/.test(p.bar().innerHTML) && /data-vx-mine="b">Open it/.test(p.bar().innerHTML), p.bar().innerHTML);
  p.state.record = { id: 'b' }; p.sb.vxWaitShow(); check('… the next one is open: no line', p.bar().hidden);
  p.state.record = { id: 'a' }; p.state.overview.queue = [{ id: 'a' }]; p.sb.vxWaitShow(); check('… nothing else waits: no line', p.bar().hidden); }
check('approved, and its fees are not in Journey yet: that comes first', /state\.done=act==='coo_approve'&&!d\.record\.inJourney\?'':d\.record\.id/.test(iv) && /state\.done=rec\.id;state\.overview=null;vxQueueSoon\(\)/.test(iv));
check('the field takes several files, and the drop too', /<input id="pdf" type="file" multiple /.test(web('invoice_verification.html')) && /vxTake\(all\)\}\);/.test(iv) && !/One file at a time/.test(iv));
check('what was read says which one of how many, and can be skipped', /\$\{state\.nth\} of \$\{state\.total\}/.test(iv) && /data-vx-next>Skip this one/.test(iv));
check('a scan that was stopped does not take the stop of the next one away', /if\(scanRequest&&scanRequest\.signal===signal\)scanRequest=null/.test(iv));
check('no Chinese in what the page says', !/[\u4e00-\u9fff]/.test(code));
console.log(`1D77: ${P} passed, ${F} failed`); process.exit(F ? 1 : 0);
