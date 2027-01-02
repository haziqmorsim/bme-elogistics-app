"""1D70: the note of AI Verification ("Fee approved. 2 fees left …") lay on the button "Approve this fee": the next click went into the
note. While a fee is open it stands at the left and lets clicks through; a note under the project number keeps the names in one line."""
import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[2] / 'web'
ok = bad = 0


def check(name, good, got=None):
    global ok, bad
    if good:
        ok += 1
    else:
        bad += 1
        print('FAIL', name, '' if got is None else repr(got)[:300])


css = re.sub(r'/\*.*?\*/', '', (WEB / 'bm_verification_v132.css').read_text(encoding='utf-8'), flags=re.S)
side = 'body.bm-v130:has(#bmDetailSide:not([hidden])) #message'
check('a click goes through the note while a fee is open', side + '.vx-toast-on{pointer-events:none}' in css)
check('the note stands at the left then, where no button is', re.search(r'@media\(min-width:1101px\)\{' + re.escape(side) + r'\{right:auto;left:22px\}\}', css))
check('after the rule that lets it be clicked', css.index('#message.vx-toast-on{opacity:1;transform:none;pointer-events:auto}') < css.index(side + '.vx-toast-on'))
html = (WEB / 'invoice_verification.html').read_text(encoding='utf-8')
check('the two are still there', 'id="bmDetailSide"' in html and 'id="message"' in html)
pq = (WEB / 'price_requests.css').read_text(encoding='utf-8')
check('the names of a price request stay in one line', '.pq-new .ql-fields:has([data-pj]){align-items:flex-start}' in pq)
js = (WEB / 'price_requests.js').read_text(encoding='utf-8')
check('marked text stays marked when the form is drawn again (else a 2 typed over a 1 becomes 21)', '[a.selectionStart,a.selectionEnd]:null' in js and 'if(at)try{n.setSelectionRange(...at)}' in js)
lq = (WEB / 'lorry_quotes.js').read_text(encoding='utf-8')
check('the same for the quotations of the lorries', 'p:a.selectionStart,e:a.selectionEnd}:null):null;' in lq and 'n.setSelectionRange(keep.p,keep.e??keep.p)' in lq)
check('one cross in the search, not two', '#search::-webkit-search-cancel-button{display:none}' in (WEB / 'bm_find.css').read_text(encoding='utf-8') and 'bm_find.css' in (WEB / 'index.html').read_text(encoding='utf-8'))
# AI Verification: what the manager decides on comes first, the next fee opens at its top, and a question is not asked twice
iv = (WEB / 'invoice_verification.js').read_text(encoding='utf-8')
at = iv.index("E('bmDetailSide').innerHTML=`")
side_js = iv[at:at + 7000]
order = [side_js.find(w) for w in ('bm-verdict-banner', 'class="bm-compare"', '${look||', '${why}', '<h3>Papers</h3>', 'data-side-approve', "fold('pdf'", "fold('past'")]   # 1D81
check('what differs, the delivery order, why, the papers, the button; the PDF and the past prices closed under it', all(x > 0 for x in order) and order == sorted(order), order)
check('another fee starts at its top', 'state.sideShown' in iv and 'side.scrollTop=0' in iv)
check('the PDF of the fee without the strip of small pages', "navpanes=0&view=FitH\"></iframe>" in iv)
check('the overview is asked for first', 'overviewSoon' in iv)
read = iv[iv.index('async function vxRenderScan('):iv.index('async function vxSelectQuote(')]
check('the invoice stands beside what was read, the fees are in sight', "vxWide(hasQuote||sharing);E('review').innerHTML=flow" in read and 'vx-read-fees' in read and '<summary>Fees' not in read)
check('the total read beside the total printed', "the same as on the invoice" in read and 'on the invoice</small>' in read)
order = [read.index(w) for w in ('id="flowInvoiceRef"', '${preview}${totals}', 'id="flowReviewed"', "'flowCreate':'flowShare'")]
check('number, fees, tick, button: in the order they are done', order == sorted(order), order)
check('in the review itself there is one column again', "main.classList.toggle('vx-two',can&&!!state.wide)" in iv and "state.step==='details'&&!state.record" in iv and ' vxPaperShow();' in iv[iv.index('function wizard('):iv.index('function wizard(') + 2200])
check('a chosen file is read at once, nothing has to be pressed (1D81)', "vxSetFile(good[0]);showSelectedPdf();E('scan').click();" in iv and 'data-vx-scan' not in iv)
light = (WEB / 'bm_cobalt_vx.css').read_text(encoding='utf-8')
check('the list of the jobs is light on a light page', '.bm-palette{background:#ffffff' in light and '.bm-palette{background:#090b0f' not in light)

# Start a job and the list of the jobs
wb = (WEB / 'quotation_workbench.js').read_text(encoding='utf-8')
page = (WEB / 'quotation_workbench.html').read_text(encoding='utf-8')
check('the list of the jobs is drawn once, its place is kept', 'LIB_HOLD' in wb and "classList.add('lib-wait')" in page and '.lib-wait' in (WEB / 'jobs_1c69.css').read_text(encoding='utf-8'))
check('with the quotations in the job the other fields are put away', '.qs-wrap.lb-on.lb-in:not(.lb-other) .qs-detail{display:none!important}' in (WEB / 'quotation_workbench.css').read_text(encoding='utf-8'))
check('packing: the saved shipments are on their way', 'Loading the saved shipments' in (WEB / 'packing_page.js').read_text(encoding='utf-8'))

# Quote Data: a long list of a haulier says for each price where it goes
sw = (WEB / 'quote_swap.js').read_text(encoding='utf-8')
check('each price of a list with several places says its place', "' to ' + words(w.r.destination)" in sw and 'ends < 2' in sw)
qr = (WEB / 'quote_records.js').read_text(encoding='utf-8')
check('of a long list the prices that changed', 'data-qswapall' in qr and 'g.rows.length > 12' in qr)

# the heading of the fees under "Origin: ... | Destination: ..." is not the ports
import sys  # noqa: E402
from types import SimpleNamespace as N  # noqa: E402
sys.path[:0] = [str(WEB.parent / 'backend'), str(WEB.parent)]
import quote_text_read as q  # noqa: E402


def ports(*rows):
    out = {}
    q._mail_facts(out, [N(cells=[{'t': c} for c in r], src=0, text=' '.join(r)) for r in rows], {})
    return out.get('pol'), out.get('pod')


got = ports(['Origin:', 'Boilermech, Subang', 'Destination:', 'Surabaya, Indonesia'], ['Description', 'Qty', 'Rate (RM)', 'Amount (RM)'])
check('the heading of the fees is no port', got == (None, None), got)
got = ports(['Origin:', 'Boilermech, Subang', 'Destination:', 'Surabaya, Indonesia'], ['Ocean freight', '2', 'Local charge', '900'])
check('a value stands beside its label: what is below is something else', got == (None, None), got)
got = ports(['Departure Place', 'Destination Place', 'Cargo'], ['Port Klang', 'Batam', 'Boiler parts'])
check('the ports under their headings are still read', got == ('Port Klang', 'Batam'), got)

print(f'1D70: {ok} passed, {bad} failed')
raise SystemExit(1 if bad else 0)
