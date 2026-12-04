// 1C27 (1C49: the Ollie chat, bm_buddy.js): AI answers are rendered from the model's markdown — safely (no HTML from the answer runs), with tables,
// lists and record buttons for [fee:123] / [quote:<id>] references. Synthetic text only.
const R = __dirname + '/../../';
const src = require('fs').readFileSync(R + 'web/bm_buddy.js', 'utf8');
const grab = n => { const i = src.indexOf('function ' + n + '('); if (i < 0) throw new Error('missing ' + n); let d = 0, j = src.indexOf('{', i); for (; j < src.length; j++) { if (src[j] === '{') d++; else if (src[j] === '}') { d--; if (!d) break; } } return src.slice(i, j + 1); };
const line = n => { const i = src.indexOf('const ' + n + '='); return src.slice(i, src.indexOf(';\n', i) + 1); };
eval(line('escapeHtml').replace(/^\s*/, '') + '\n' + line('REF_RX') + '\n' + grab('refChip') + '\n' + grab('mdInline') + '\n' + grab('md') + '\nglobalThis.md=md;');
let pass = 0, fail = 0;
const check = (name, ok, info) => { if (ok) pass++; else { fail++; console.log('FAIL', name, '<-', String(info).slice(0, 300)); } };
const refs = { 'fee:12': 'OCEAN FREIGHT · TP1001T · RM 4,000.00', 'quote:11111111-1111-4111-8111-111111111111': 'Q-7 · TP1001T' };

let h = md('<img src=x onerror=alert(1)> **bold** <script>x</script>', refs);
check('no HTML from the answer', !/<img|<script/i.test(h) && h.includes('&lt;img') && h.includes('<strong>bold</strong>'), h);
h = md('[click](javascript:alert(1)) and [ok](https://example.org/a)', refs);
check('only http(s) links', !/href="javascript/i.test(h) && h.includes('href="https://example.org/a"'), h);
h = md('Total RM 4,000.00 [fee:12] see [quote:11111111-1111-4111-8111-111111111111] and [fee:99]', refs);
check('reference buttons', (h.match(/data-ai-ref=/g) || []).length === 3 && h.includes('data-ai-ref="fee:12"') && h.includes('OCEAN FREIGHT'), h);
check('a reference not given by a tool shows as its code', h.includes('data-ai-ref="fee:99"') && h.includes('fee:99'), h);
h = md('| Supplier | Total |\n|---|---:|\n| Alpha | RM 4,150.00 |\n| Beta **best** | RM 3,760.00 |', refs);
check('tables', h.includes('<table') && (h.match(/<tr>/g) || []).length === 3 && h.includes('class="num"') && h.includes('<strong>best</strong>'), h);
h = md('# Title\n- one\n- two\n\n1. first\n2. second\n\nplain line\nnext line', refs);
check('headings and lists', h.includes('<h4') && h.includes('<ul><li>one</li><li>two</li></ul>') && h.includes('<ol><li>first</li>') && h.includes('plain line<br>next line'), h);
h = md('```\n<b>code</b>\n```\n`x<y`', refs);
check('code stays text', h.includes('<pre class="ai-code">&lt;b&gt;code&lt;/b&gt;') && h.includes('<code>x&lt;y</code>'), h);
h = md('', refs);
check('empty answer', h === '', h);
check('widget asks with a job id and a long timeout', src.includes("'X-Scan-Job':job") && src.includes('200000'));
check('saved AI answers re-render with their references', src.includes("refs:Object.assign(refsFrom(c.facts),d.refs||{})") && src.includes('md(m.text,m.refs||{})') && src.includes('store.write(msgs'));

console.log(`test_v1c27_ai_widget: ${pass} passed, ${fail} failed`);
if (fail) process.exit(1);
