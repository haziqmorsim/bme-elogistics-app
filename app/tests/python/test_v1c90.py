"""1C90 — the opening film made new (bm3d_opening.js; the old diorama retired); one work order per job and supplier, also
when it is asked for again from an old page or a pasted link, and a link that opens one work order (#workorder/<id>);
the phone's job workflow in two columns, the "Notification sent" card at the top, Ollie's hello above the owl, phone card
labels with a space between their parts, full-width Sort and search on phones; an AI answer about a scanned page (not the
page's text) left to Tesseract instead of read as a blank or non-invoice page. Synthetic data only; the database part
runs only on the test database; the AI calls go to a stand-in on this computer."""
import json
import os
import re
import sys
import tempfile
import threading
import http.server
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
P = F = 0
CJK = re.compile('[\u3000-\u9fff\uac00-\ud7af]')


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:500])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


# ── the opening film ─────────────────────────────────────────────────────────────────────────────────────────────────
idx = read('web/index.html')
check('the new film is loaded and no page loads the old diorama (a copy left in an older folder is never used)',
      'bm3d_opening.js?v=1C90' in idx and (APP / 'web' / 'bm3d_opening.js').is_file()
      and all('bm3d_diorama' not in h.read_text(encoding='utf-8') for h in (APP / 'web').glob('*.html')))
check('the intro plays the new film (the old one only as a fallback)', 'cine.opening' in read('web/bm_intro.js'))
for f in ('web/bm3d_opening.js', 'web/bm_intro.js', 'web/bm_intro.css'):
    check('English only: ' + f, not CJK.search(read(f)))

# ── work orders: one per job and supplier; a link to one work order ─────────────────────────────────────────────────────
wo_py = read('backend/workorders.py')
check('the server opens the work order a job already has for that supplier instead of drafting a second',
      'def _live_for(doc, supplier_id):' in wo_py and "return {'existing': live[0], 'number': number, 'supplier': _clean(sup.get('name'), 160)}" in wo_py
      and "return {'existing': live[0], 'number': number, 'supplier': g.get('name') or ''}" in wo_py)
wo_js = read('web/workorders.js')
check('the work order page opens the existing one and says so', 'if(d.existing&&d.existing.id){await open(d.existing.id);' in wo_js)
wv = read('web/workorder_view.js')
check('#workorder/<id> opens that work order — on arrival and in an open page',
      r"const oneHash=h=>/^#workorder\/([a-f0-9-]{36})$/i.exec(h||'');" in wv and 'else if(openOne)setTimeout(()=>go({openWo:openOne[1]}),650);' in wv
      and "const m=oneHash(location.hash);if(m){go({openWo:m[1]});return}" in wv)
qw = read('web/quotation_workbench.js')
check('a job page opened on its own opens the work order itself (not the list)',
      "location.assign('index.html#workorder')" not in qw and qw.count("index.html#workorder/") >= 5
      and 'href="index.html#workorder/${esc(o.id)}" data-open-wo="${esc(o.id)}"' in qw)
check('the link survives the sign-in', r'^#(delivery|workorder)(\/[a-f0-9-]{36})?$' in read('web/login.html'))

# ── comfort on phones and the computer ─────────────────────────────────────────────────────────────────────────────────
pf_css, pf_js = read('web/bm_phone_fit.css'), read('web/bm_phone_fit.js')
check('phone: the job workflow is two columns for real, the work order step across the last row',
      '#quoteEditor .workflow-steps:not(#a):not(#b){display:grid!important}' in pf_css
      and '.workflow-steps:not(#a):not(#b) button:last-child:nth-child(odd){grid-column:1 / -1}' in pf_css
      and '.workflow-steps:not(#a){grid-template-columns:repeat(2,minmax(0,1fr))!important' in pf_css)
check('phone cards: a heading\'s parts keep a space between them', 'const words = el =>' in pf_js and "th.getAttribute('aria-label') || words(th)" in pf_js)
ns = read('web/bm_notify_sent.js')
check('"Notification sent" at the top right, the app\'s font and cobalt links (no old teal)',
      "top:${phone?'calc(66px + env(safe-area-inset-top,0px))':'78px'}" in ns and 'right:18px;bottom:18px' not in ns
      and '#5eead4' not in ns and '#0b6f63' not in ns and 'Barlow' in ns)
bb, pb = read('web/bm_buddy.css'), read('web/bm_phone_bar.css')
check('Ollie\'s hello above the owl (it covered the back-to-top button), on phones too',
      '.bmb-nudge{position:fixed;right:22px;bottom:98px;' in bb and '.bmb-nudge{right:14px;bottom:calc(var(--bm-tabbar-h,64px) + 82px' in bb)
check('… and it steps aside with the owl while scrolling on a phone', 'html body.bpb-float-hide .bmb-nudge{opacity:0!important' in pb)
check('phone: Quote records\' Sort takes the row when it is alone',
      "qr-sf-sort${modes.length > 1 ? ' qr-sf-alone' : ''}" in read('web/quote_records.js') and 'html body .qr-app .qr-search2 .qr-sf-alone' in read('web/quote_records.css'))
check('phone: the Packing List search takes the row', '.pk-tools .pk-shipsearch{flex:1 1 100%;display:flex}' in read('web/packing_page.css'))
for f in ('web/workorder_view.js', 'web/workorders.js', 'web/bm_notify_sent.js', 'web/bm_phone_fit.js', 'web/bm_buddy.css', 'web/bm_phone_bar.css',
          'web/bm_phone_fit.css', 'web/quote_records.js', 'web/quote_records.css', 'web/packing_page.css'):
    check('English only: ' + f, not CJK.search(read(f)))

# ── an AI answer about a scanned page is not a reading ─────────────────────────────────────────────────────────────────
import ai_page_reader as A  # noqa: E402
cases = {"I read 1 PDF, 0 photo and 1 text part(s). Example total MYR 1,234.00.": True,
         "I'm sorry, but I can't read the text in this image.": True, "Sorry, the image is too blurry to transcribe.": True,
         "This image shows a tax invoice from a logistics company.": True, "The page is blank.": True,
         "There is no readable text on this page.": True, "Unfortunately the scan is cut off.": True,
         "I cannot transcribe this page because it is rotated.": True, "The document appears to be a delivery order.": True,
         "This page is intentionally left blank": False, "This Page Intentionally Left Blank": False,
         "I-LOGISTICS SDN BHD\nTAX INVOICE\nInvoice No: IL-001   Date: 01/12/2026\n1  HAULAGE   1  TRIP   850.00   850.00\nTOTAL   850.00": False,
         "EXAMPLE HAULAGE SDN BHD\nTAX INVOICE\nInvoice No : EH-INV-26-0457": False, "2": False, "": False,
         "THE IMAGE PRINTING CO\nINVOICE\nNo 55\nTotal 100.00\nBalance 100.00": False, "The Image Printing Co\nInvoice No 55\nTotal 100.00": False,
         "I Ling Trading\nTax Invoice\nNo. 77   12/11/2026\nTotal 300.00": False, "Thank you for your business.": False}
wrong = [(k[:40], v) for k, v in cases.items() if A.about_the_page(k) != v]
check('an answer that talks about the page is told from a page — a page starting "I" or "The image" is still a page', not wrong, wrong)

GOOD = 'EXAMPLE HAULAGE SDN BHD\nTAX INVOICE   No: EH-26-0001   Date 03/09/2026\nHAULAGE   1,250.00\nTOTAL 1,250.00'
HITS, MODE = [], {}


class _H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        json.loads(self.rfile.read(int(self.headers['content-length'])))
        HITS.append(1)
        out = json.dumps({'content': [{'type': 'text', 'text': MODE.get('text', GOOD)}]}).encode()
        self.send_response(200); self.send_header('content-length', str(len(out))); self.end_headers(); self.wfile.write(out)


srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), _H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
cache_dir = tempfile.mkdtemp()
saved = {k: os.environ.get(k) for k in ('BM_AI_API_URL', 'ANTHROPIC_API_KEY', 'BM_AI_OCR_CACHE', 'BM_AI_OCR_MODEL')}
os.environ.update({'BM_AI_API_URL': 'http://127.0.0.1:%d/v1/messages' % srv.server_address[1], 'ANTHROPIC_API_KEY': 'test-only',
                   'BM_AI_OCR_CACHE': cache_dir, 'BM_AI_OCR_MODEL': 'claude-haiku-5-5'})
real_take, real_pause = A.take_page, A._pause_file
try:
    A.take_page = lambda: True
    A._pause_file = (lambda f: (lambda: f))(os.path.join(cache_dir, 'pause'))
    MODE['text'] = "I'm sorry, but I can't read the text in this image."
    t1 = A.transcribe('cGFnZTE=', 1)
    why = getattr(A.LAST, 'why', '')
    t2 = A.transcribe('cGFnZTE=', 1)
    check('a sentence about the page is no reading (Tesseract reads that page), and it is not kept: asked again next time',
          t1 is None and t2 is None and "not the page's text" in why and len(HITS) == 2, (t1, why, HITS))
    MODE['text'] = 'Here is the transcription:\n' + GOOD
    HITS.clear()
    t3 = A.transcribe('cGFnZTE=', 1)
    t4 = A.transcribe('cGFnZTE=', 1)
    check('a real page is read and kept (a "Here is the transcription:" line in front is dropped)', t3 == GOOD and t4 == GOOD and len(HITS) == 1, (t3, HITS))
    # a sentence kept by an older version is not taken from the kept readings
    junk_png = 'cGFnZTk='
    path = A._cache_path(junk_png, 1)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Path(path).write_text('This image shows an invoice.', encoding='utf-8')
    MODE['text'] = GOOD
    HITS.clear()
    check('a kept sentence (from before) is not used — the page is asked again', A.transcribe(junk_png, 1) == GOOD and len(HITS) == 1, HITS)
finally:
    A.take_page, A._pause_file = real_take, real_pause
    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    srv.shutdown()

check('changelog explains round 90', '第 90 版' in read('../docs/CHANGELOG_zh.txt'))

# ── the database part: one work order per job and supplier ─────────────────────────────────────────────────────────────
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    os.environ['BM_SERVERLESS'] = '1'
    import quotation_board as qb
    import workorders as wos
    mgr = {'id': 1, 'displayName': 'Manager QA', 'role': 'manager', 'username': 'mgr@example.test'}
    usr = {'id': 2, 'displayName': 'User QA', 'role': 'user', 'username': 'user@example.test'}
    base = {'version': 59, 'meta': {'project': 'PB1234', 'customer': 'EXAMPLE CO', 'origin': 'EXAMPLE SITE', 'destination': 'EXAMPLE PORT'},
            'suppliers': [{'id': 'a', 'name': 'Example Freight'}, {'id': 'b', 'name': 'Sample Shipping'}],
            'sections': [{'id': 's', 'name': 'Charges', 'rows': [{'id': 'r1', 'name': 'Ocean freight', 'bids': {'a': {'rate': '100', 'qty': '3', 'uom': 'W/M'}, 'b': {'rate': '90', 'qty': '3', 'uom': 'W/M'}}}]}]}
    q1 = qb.save_doc(json.loads(json.dumps(base)), actor=usr)
    qb.decision_action(q1['id'], 'finalize', supplier_id='a', actor=mgr)
    made = wos.ensure_from_quotation(qb.get_doc(q1['id']), mgr).get('made') or {}
    check('approved: its work order is made (as before)', made.get('id') and made.get('supplier') == 'Example Freight', made)
    again = wos.from_quotation(qb.get_doc(q1['id']), mgr, '')
    check('asked again for the chosen supplier (an old page, a pasted link): the same work order, no second draft',
          'order' not in again and (again.get('existing') or {}).get('id') == made.get('id') and again.get('supplier') == 'Example Freight', again)
    other = wos.from_quotation(qb.get_doc(q1['id']), mgr, 'b')
    check('another supplier of the job still gets a draft of its own', 'order' in other and other['order']['header']['supplier'] == 'Sample Shipping', other)
    wos.cancel(made['id'], 'Replaced (test)', mgr)
    after = wos.from_quotation(qb.get_doc(q1['id']), mgr, '')
    check('a cancelled work order does not stop a new one', 'order' in after and after['order']['header']['supplier'] == 'Example Freight', after)
    # a work order made before 1C85 has no supplier written: it is the chosen forwarder's
    old = dict(after['order'])
    old.pop('isNew', None)
    old['id'] = ''
    old['autoNumber'] = True
    old['source'] = {k: v for k, v in old['source'].items() if k != 'supplierId'}
    saved_old = wos.save(old, mgr)
    legacy = wos.from_quotation(qb.get_doc(q1['id']), mgr, '')
    check('… and an older work order without its supplier written counts for the chosen forwarder',
          (legacy.get('existing') or {}).get('id') == saved_old.get('id'), legacy)
    # a fumigation supplier's work order
    svc = json.loads(json.dumps(base))
    svc['services'] = [{'kind': 'Fumigation', 'name': 'Fumigation of wooden cases', 'supplier': 'Example Pest Control', 'rate': '180', 'qty': '1', 'uom': 'SET'}]
    q2 = qb.save_doc(svc, actor=usr)
    qb.decision_action(q2['id'], 'finalize', supplier_id='a', actor=mgr)
    allm = wos.ensure_from_quotation(qb.get_doc(q2['id']), mgr).get('all') or []
    pest = next((m for m in allm if m.get('supplier') == 'Example Pest Control'), {})
    sv = wos.from_quotation(qb.get_doc(q2['id']), mgr, 'svc:EXAMPLEPESTCONTROL')
    check('a fumigation supplier asked again: its own work order is opened', (sv.get('existing') or {}).get('id') == pest.get('id') and pest.get('id'), (sv, allm))

print('test_v1c90: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
