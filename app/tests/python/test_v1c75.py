"""1C75 — job numbers J-<n>; the job → work order step; the 3D scenes and the sign-in film. Synthetic data only.

  · J-<n> on screen, Q-<n> kept in the database (a copy of the app of an earlier version on the same database never sees a
    number it does not know), typed as J-12, Q-12 or 12
  · after the approval: a next-step bar under the job's title, step 05 "Work order" of the job's workflow, the work
    order's state in the job list; the work order gets the job's requester and the supplier's own quote number
  · the sign-in film: a scrim behind the words, a mast out of the opening shot; the light Insights map draws its routes
    and heat (they were white on white)
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'backend')]
passed = 0


def check(name, ok, info=''):
    global passed
    if not ok:
        raise AssertionError('FAIL %s %s' % (name, str(info)[:400]))
    passed += 1


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


import job_numbers as jn  # noqa: E402

# ── job numbers ──────────────────────────────────────────────────────────────────────────────────────────────────
check('shown as J-<n>: Q-12 → J-12, anything else unchanged',
      jn.display('Q-12') == 'J-12' and jn.display('Q-0012') == 'J-0012' and jn.display('INV-1') == 'INV-1' and jn.display(None) is None and jn.display('') == '')
check('typed as J-12, j 12, Q12 or 12 — kept as Q-12; a project number is not a job number',
      jn.stored('J-12') == 'Q-12' and jn.stored('j 12') == 'Q-12' and jn.stored('Q12') == 'Q-12' and jn.stored('12') == 'Q-12'
      and jn.stored('PB1409') == '' and jn.stored('') == '')
check('the same job, however it is written', jn.same('J-7', 'Q-7') and not jn.same('J-7', 'Q-70') and not jn.same('', ''))
check('a sentence the app wrote: its job numbers as J- (never inside another reference)',
      jn.text('Job Q-12 — see Q-13.') == 'Job J-12 — see J-13.' and jn.text('REF-Q-12') == 'REF-Q-12' and jn.text('Q-12A') == 'Q-12A')
t = jn.tree({'quotationNumber': 'Q-5', 'quoteRef': 'Q-2211',
             'orders': [{'source': {'kind': 'quotation', 'number': 'Q-5'}, 'headNote': 'A → B · as quoted in Q-5',
                         'notes': 'Based on job Q-5 (approved).', 'yourReference': 'Q-99'}],
             'entries': [{'source': 'quotation', 'ref': 'Q-5', 'label': 'Quotation Q-5 · selected'},
                         {'source': 'invoice', 'ref': 'Q-77', 'label': 'Invoice Q-77', 'project': 'Q-75'}],
             'trip': {'quotation': {'number': 'Q-5', 'revisions': [{'number': 'Q-6'}]}}, 'idx': [{'label': 'Q-5 PB1409 X'}]})
check('an answer of the server: job numbers by their key only — a supplier\'s reference "Q-2211" stays as it is',
      t['quotationNumber'] == 'J-5' and t['quoteRef'] == 'Q-2211' and t['orders'][0]['source']['number'] == 'J-5'
      and t['orders'][0]['yourReference'] == 'Q-99' and t['entries'][0]['ref'] == 'J-5' and t['entries'][1]['ref'] == 'Q-77'
      and t['trip']['quotation']['revisions'][0]['number'] == 'J-6' and t['entries'][1]['project'] == 'J-75', t)
check('… the labels and the work order\'s two sentences from its job',
      t['entries'][0]['label'] == 'Job J-5 · selected' and t['idx'][0]['label'] == 'J-5 PB1409 X' and t['entries'][1]['label'] == 'Invoice Q-77'
      and t['orders'][0]['headNote'].endswith('as quoted in J-5') and t['orders'][0]['notes'].startswith('Based on job J-5'))
srv = read('server.py')
check('every JSON answer of the server goes through it (only when it holds a "Q-…" value)',
      'import job_numbers' in srv and "if b'\"Q-' in blob:" in srv and 'job_numbers.tree(payload)' in srv)
import quotation_board as qb  # noqa: E402
check('a job number typed J-1234 (or Q-1234, 1234) is kept as Q-1234; the message says J-',
      qb.normalize_requested_number('J-1234') == 'Q-1234' and qb.normalize_requested_number('q 7') == 'Q-7' and qb.normalize_requested_number('55') == 'Q-55')
try:
    qb.normalize_requested_number('J-0')
    bad = ''
except ValueError as e:
    bad = str(e)
check('… a wrong one says how to write it', 'J- followed by 1 to 15 digits' in bad, bad)
check('the database keeps Q-<n> (new jobs too) — an earlier version on the same database never renumbers them',
      ("return f'Q-{next_n:02d}'" in read('backend/quotation_board.py') or "return job_numbers.next_stored(_used_quotation_numbers(conn))" in read('backend/quotation_board.py'))   # 1C85: Q-<YYMMDDnn>, digits still
      and "QUOTATION_NUMBER_PATTERN=re.compile(r'Q-\\d{1,15}')" in read('backend/quotation_board.py'))
wn = read('backend/workflow_notify.py')
check('approval e-mails name a Job and its J- number', "NAME = {'verification': 'Invoice review', 'quotation': 'Job'}" in wn
      and 'label = job_numbers.text(label)' in wn and "'Open the job'" in wn)
import workflow_notify  # noqa: E402
check('… the e-mail title', workflow_notify._label('quotation', {'label': 'Q-12'}) == 'J-12' and workflow_notify._label('verification', {'label': 'Q-12'}) == 'Q-12')
ai = read('backend/ai_tools.py')
check('the AI reads job numbers as J- and finds J-12 (or Q-12)', 'out = job_numbers.tree(out)' in ai and "k = _key(job_numbers.stored(want) or want)" in ai
      and "[JQ]\\s?-\\s?(\\d{1,5})" in read('backend/ai_agent.py'))
check('the job\'s Excel says Job No. J-<n>', "ws.cell(3,6,'Job No.');ws.cell(3,8,txt(job_numbers.display(doc.get('quotationNumber'))))" in read('backend/quotation_excel_export.py'))
check('a trip, a work order linked to a job keep its number as Q-<n> (the page sends J-<n>)',
      "trip['quotationNumber'] = _clean(job_numbers.stored(quotation_number) or quotation_number, 20)" in read('backend/trip_requests.py')
      and "'number': job_numbers.stored(src.get('number')) or _clean(src.get('number'), 30)" in read('backend/workorders.py'))
wb, wbh = read('web/quotation_workbench.js'), read('web/quotation_workbench.html')
check('the job page: "Job no." J-…, typed J-12 / Q-12 / 12', '<label for="quoteNumberInput">Job no.</label>' in wbh and ('placeholder="Auto · or type e.g. J-1000000"' in wbh or 'placeholder="Auto · e.g. J261217-01"' in wbh or 'placeholder="Auto · e.g. J2612-01"' in wbh)
      and "v='J-'+v.replace(/^[JQ]-?/,'')" in wb and ("toast('The job number is J- followed by 1–15 digits" in wb or "toast('The job number is like J261217-01" in wb or "toast('The job number is like J2612-01" in wb))
out = subprocess.run(['node', '-e', r"""const S=require(process.argv[1]);const r=q=>S.parse(q,{today:'2026-12-12'});
console.log(JSON.stringify([r('Q-73').terms,r('q73').terms,r('Q1 2026').period&&r('Q1 2026').period.label,r('PB1409 Q-2').terms]))""",
                      os.path.join(ROOT, 'web', 'bm_smart_search.js')], capture_output=True, text=True, timeout=60)
check('searching the old way (Q-73, q73) finds J-73; Q1 2026 stays a quarter',
      out.stdout.strip() == '[["J-73"],["J-73"],"Q1 2026",["PB1409","J-2"]]', out.stdout + out.stderr)
check('the AI Verification job picker says job', '<span>Job</span></h2>' in read('web/invoice_verification.html') and '<select id="quote" aria-label="Job"><option value="">Load jobs…</option>' in read('web/invoice_verification.html')
      and 'placeholder="Project no. or job no., e.g. PB0958"' in read('web/invoice_verification.html'))

# ── job → work order ─────────────────────────────────────────────────────────────────────────────────────────────
check('after the approval: a next-step bar under the job\'s title — the work order, where it has got to, one button to it',
      '<section id="qxNext" class="qx-next" aria-live="polite" hidden></section>' in wbh and 'function paintNextStep(w){' in wb
      and "['draft',`Made from this job when it was approved — check it, then issue it.`]" in wb
      and "['issued',`Issued — print it, have the supplier sign it, then attach the signed copy.`]" in wb
      and ("${o?'Open work order':'Create work order'}" in wb or "o?'Open work order':'Create work order'}" in wb))
check('… step 05 "Work order" of the job\'s workflow (its number and state; a click opens it)',
      'id="wfWorkOrder" class="wf-wo" disabled' in wbh and "$('#wfWorkOrder')?.addEventListener('click'" in wb)
check('… the approval scrolls to the bar and says so', "“Open work order” at the top takes you to it." in wb and "b.classList.add('flash')" in wb)
check('… back from the work order to the same job: its state is read again',
      "type:'BM_QUOTE_SHOWN',id:ref" in read('web/bm_notify.js') and "e.data.type!=='BM_QUOTE_SHOWN'" in wb)
check('the job list: its work order and its state (draft / issued / signed); a click opens it',
      'data-wo-chip="${esc(o.id)}"' in wb and "if(wc){e.stopPropagation();if(!woNav({openWo:wc.dataset.woChip}))" in wb
      and '#quoteLibrary .quotation-status.status-wo[data-wo-chip].wo-signed' in read('web/quotation_workbench.css'))
wo = read('backend/workorders.py')
check('the work order from a job: the requestor is who asked for the job (else who made it); the approver issues it',
      "requestor = _clean(meta.get('requestedBy'), 80) or _clean(doc.get('createdBy'), 80) or who" in wo
      and "'requestor': requestor, 'issuedBy': who," in wo)
check('… "Your reference" is the supplier\'s own quote number (read when its quotation was added to the job)',
      "refs = trip_requests.quote_refs_of(doc.get('id'))" in wo and "'yourReference': your_ref," in wo and 'def quote_refs_of(quotation_id):' in read('backend/trip_requests.py'))
check('… its sentences name the job as J-', "number = job_numbers.display(_clean(doc.get('quotationNumber'), 30))" in wo)

if os.environ.get('BM_V157A_DB_TESTS') == '1' and os.environ.get('BM_TEST_SQLITE'):
    import trip_requests  # noqa: E402
    import uuid  # noqa: E402
    qid = str(uuid.uuid4())
    trip_requests.register('a' * 64, 'Example Haulage Sdn Bhd', 'EXQ-2026-0915', qid, '', {'username': 'qa', 'name': 'QA'})
    refs = trip_requests.quote_refs_of(qid)
    check('the supplier quote numbers of a job (TEST database)', refs == [{'supplier': 'Example Haulage Sdn Bhd', 'quoteRef': 'EXQ-2026-0915'}], refs)
    check('… none for an unknown job', trip_requests.quote_refs_of(str(uuid.uuid4())) == [] and trip_requests.quote_refs_of('') == [])

# ── 3D and the look ──────────────────────────────────────────────────────────────────────────────────────────────
auth = read('web/bm_auth_v164.css')
check('sign-in film: a soft scrim behind the words (light and dark) — readable whatever passes behind',
      '.bml3d-shade::after{content:"";position:absolute;inset:0;pointer-events:none;' in auth and 'html[data-theme="light"] .bml3d-shade::after' in auth)
check('… the floodlight mast is out of the opening shot', "const FLOOD=[[-66,10],[40,40],[-40,-30],[48,-24]];" in read('web/bm3d_cine.js')
      and 'for(const [x,z] of[[-40,40]' not in read('web/bm3d_cine.js'))
e3 = read('web/bm3d.js')
check('the 3D engine blends colour × alpha shaders properly ("premul")', "else if(blend==='premul'){gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA)}" in e3)
im = read('web/insights_map3d.js')
check('the light Insights map draws its routes and heat (darker, blended — they were white on white)',
      "color:lt?'#1d4fb8':'#7aa2ff',color2:lt?'#6f95e6':'#d3e0ff',blend:lt?'premul':'add'" in im and "blend:st.theme==='light'?'premul':'add'" in im)
idx, lg = read('web/index.html'), read('web/login.html')
check('the changed files load fresh (1C75 or later)', re.search(r'quotation_workbench\.html\?v=1C(7[5-9]|[89]\d)', idx) and re.search(r'bm_smart_search\.js\?v=1C(7[5-9]|8\d)', idx) and all(x in idx for x in (
      'invoice_verification.html?v=1C75', 'bm_buddy.js?v=1C75', 'insights_map3d.js?v=1C75', 'bm3d_cine.js?v=1C75')) and re.search(r'["/]bm3d\.js\?v=1C(7[5-9]|[89]\d)\b', idx) and 'bm_auth_v164.css?v=1C75' in lg and re.search(r'quotation_workbench\.js\?v=1C(7[5-9]|[89]\d)\b', wbh)
      and re.search(r"const V='1C(7[5-9]|[89]\d)'", read('web/workorder_view.js')) and re.search(r'workorder_view\.js\?v=1C(7[5-9]|[89]\d)', idx))   # 1C79: newer since
cjk = re.compile(r'[㐀-鿿豈-﫿]')
check('English only in what changed', not any(cjk.search(read(p)) for p in ('backend/job_numbers.py', 'web/bm_notify.js', 'web/insights_map3d.js', 'web/bm_auth_v164.css')))
print('%d checks passed' % passed)
