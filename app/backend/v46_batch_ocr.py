"""Bounded concurrent multi-invoice PDF scan. Each page is processed independently.

This improves responsiveness versus scanning a 22-page mixed invoice bundle in a
single serial loop. References are NEVER copied into OCR candidate values.
"""
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import time
from collections import OrderedDict
from pathlib import Path
import json, os, subprocess, sys, tempfile, signal, threading

import pdf_turn


def _cpu_quota():
    """CPUs this container may really use (cgroup quota), or None when there is no limit (a PC)."""
    try:
        q, period = open('/sys/fs/cgroup/cpu.max').read().split()[:2]
        return None if q == 'max' else int(q) / int(period)
    except (OSError, ValueError):
        pass
    try:
        q = int(open('/sys/fs/cgroup/cpu/cpu.cfs_quota_us').read())
        p = int(open('/sys/fs/cgroup/cpu/cpu.cfs_period_us').read())
        return None if q <= 0 else q / p
    except (OSError, ValueError):
        return None


# 1D10: requests no longer wait for each other: at most so many page workers at a time in this server (its memory)
_WORKERS = threading.BoundedSemaphore(6)


def run_page(temp_name, page_index, light=False, ai=False, force2=False, keep_other=False):
    with pdf_turn.away(), _WORKERS:
        out = _run_page(temp_name, page_index, light, ai, force2, keep_other)
    if out == 'AGAIN':
        return run_page(temp_name, page_index, light=True, keep_other=keep_other)
    return out


def _run_page(temp_name, page_index, light=False, ai=False, force2=False, keep_other=False):
    """OCR one page in its own worker process (hard time limit; a lighter retry without the 300 dpi re-read).
    1C57c: ai=True — Claude reads the page (Haiku, and Sonnet once when Haiku was not sure); only when Claude gave no
    reading (busy, error) the result says so (aiNeedsFull) and the caller has Tesseract read the page, after the other
    pages (never several full readings at once). A page Claude read is never read again."""
    worker = str(Path(__file__).with_name('v46_scan_worker.py'))
    page_seconds = _page_seconds()
    if ai:
        page_seconds = max(page_seconds, 240)   # Haiku (40 s) and, for an unsure page, Sonnet (75 s), each with up to 45 s waiting for a busy service
    try:
        # Isolate a whole process tree: Tesseract is a child of the
        # Python scan worker. subprocess.run(timeout=...) can leave
        # child OCR processes holding stdout pipes open after timeout.
        command=[sys.executable, worker, temp_name, str(page_index+1)]
        opts={'stdout':subprocess.PIPE,'stderr':subprocess.PIPE,
              'text':True,'cwd':str(Path(__file__).resolve().parent.parent),
              'env':dict(os.environ,BM_OCR_PREFETCH='0',OMP_THREAD_LIMIT='1',
                         **({'BM_SIDE':'0'} if _WORKERS._value<5 else {}),      # 1D44: several pages at once: each keeps to one processor
                         **({'BM_NO_REREAD':'1'} if light else {}),
                         **({'BM_AI_DEFER_FULL':'1'} if ai else {'BM_AI_PAGE_READ':'0'}),
                         # 1C85 (5): the page's text lines come back with it — an invoice printed over several pages is
                         # proved with all its pages together (document_table_check); dropped after that check
                         BM_KEEP_TABLE_LINES='1', BM_ASKED_AT=repr(time.time()), **({'BM_AI_OCR_FORCE2':'1'} if force2 else {}),
                         **({'BM_KEEP_OTHER_PAGES':'1'} if keep_other else {}))}
        if os.name == 'nt':
            opts['creationflags']=getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0)
        else:
            opts['start_new_session']=True
        proc=subprocess.Popen(command,**opts)
        try:
            with pdf_turn.away():
                stdout,stderr=proc.communicate(timeout=page_seconds if not light else max(30, page_seconds // 2))
        except subprocess.TimeoutExpired:
            if os.name=='nt':
                subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],
                    capture_output=True,timeout=6,check=False)
            else:
                try:os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:pass
            try:proc.communicate(timeout=3)
            except subprocess.TimeoutExpired:pass
            raise TimeoutError('OCR page exceeded %ss; worker tree terminated' % (page_seconds if not light else max(30, page_seconds // 2)))
        if proc.returncode != 0:
            raise RuntimeError(stderr[-240:] or 'OCR worker nonzero exit')
        out = json.loads(stdout.strip().splitlines()[-1])
        if light:
            for inv in out.get('invoices') or []:
                inv['ocrWarnings'] = list(inv.get('ocrWarnings') or []) + [
                    'Page %d took too long for the 300 dpi re-read on this computer and was read once at normal '
                    'resolution — check the invoice number, the date and every amount on the PDF' % (page_index + 1)]
        return out
    except TimeoutError as error:
        if ai:
            return {'aiNeedsFull': True, 'invoices': [], 'pageErrors': []}
        if not light:
            return 'AGAIN'
        return {'scanAudit': {'selectedPages': 1, 'successfulPages': 0,
                'failedPages': 1, 'feeCandidates': 0, 'unverifiedAmounts': 0},
                'invoices': [], 'pageErrors': [{'page': page_index+1,
                'error': type(error).__name__ + ': '+str(error)[:160]}]}
    except (subprocess.TimeoutExpired, ValueError, IndexError, RuntimeError, OSError) as error:
        return {'scanAudit': {'selectedPages': 1, 'successfulPages': 0,
                'failedPages': 1, 'feeCandidates': 0, 'unverifiedAmounts': 0},
                'invoices': [], 'pageErrors': [{'page': page_index+1,
                'error': type(error).__name__ + ': '+str(error)[:160]}]}


MAX_PROOF_PAGES = 8      # pages read again by the stronger model in one scan (each costs a Sonnet reading, about 1-2 US cents)


def _page_models(outcome):
    return {str(inv.get('aiModel') or '') for inv in (outcome or {}).get('invoices') or []}


def _page_lines(outcome):
    return [l for inv in (outcome or {}).get('invoices') or [] for l in (inv.get('tableLines') or [])]


def _page_fees(outcome, page_no):
    out = []
    for inv in (outcome or {}).get('invoices') or []:
        for f in inv.get('fees') or []:
            f = dict(f)
            f['page'] = f.get('page') or page_no
            out.append(f)
    return out


def _try_pages(doc, swap, by_page, again):
    """doc with the pages in swap taken from the stronger model's reading — or None when it still does not add up."""
    import copy
    from invoice_scanner import document_table_check, reconcile_unit_price, tax_tail_fix
    d = copy.deepcopy(doc)
    pages = sorted(set(int(p) for p in d.get('pages') or []))
    fees = [f for f in d.get('fees') or [] if int(f.get('page') or 0) not in swap]
    for p in swap:
        for f in _page_fees(again[p], p):
            try:
                tax_tail_fix(f); reconcile_unit_price(f)
            except Exception:   # noqa: BLE001
                pass
            fees.append(f)
    fees.sort(key=lambda f: (int(f.get('page') or 0), int(f.get('lineNumber') or 0)))
    d['fees'] = fees
    lines = []
    for p in pages:
        lines += _page_lines(again[p] if p in swap else by_page.get(p))
    if not lines:
        return None
    d['tableLines'] = lines
    d.pop('tablePages', None)
    d['tableCheck'] = {}
    document_table_check(d)
    return d if (d.get('tableCheck') or {}).get('validated') else None


def prove_with_stronger_model(blob, ordered_pages, page_results, invoices):
    """1C85 (5) · How a Haiku reading is known to be right: its rows add up to the total printed on the invoice. A page
    without a printed total (page 1 of an invoice over two pages) cannot be proved by itself — the invoice is proved
    with all its pages together. When it does not add up and Haiku read some of its pages alone, the stronger model
    (Sonnet) reads those pages again; its reading replaces Haiku's only when the invoice then adds up to the printed
    total, to the cent. Otherwise nothing changes and the invoice stays marked for checking on the PDF."""
    try:
        import ai_page_reader as apr
        if os.environ.get('BM_AI_CROSS_CHECK', '1') == '0' or not apr.enabled() or not apr.model(2):
            return
        fast = apr.model(1)
    except Exception:   # noqa: BLE001
        return
    by_page = {int(i) + 1: r for i, r in zip(ordered_pages, page_results)}
    todo = []
    for doc in invoices:
        pages = sorted(set(int(p) for p in doc.get('pages') or []))
        if (doc.get('tableCheck') or {}).get('validated') or len(pages) < 2 or not doc.get('fees'):
            continue
        if not apr._TOTAL_LINE.search('\n'.join(map(str, doc.get('tableLines') or []))):
            continue                                  # no printed total to prove it with
        quick = [p for p in pages if fast in _page_models(by_page.get(p)) and _page_lines(by_page.get(p))]
        if quick:
            todo.append((doc, quick))
    want = []
    for _, quick in todo:
        for p in quick:
            if p not in want and len(want) < MAX_PROOF_PAGES:
                want.append(p)
    if not want:
        return
    fd, temp_name = tempfile.mkstemp(prefix='bm_ocr_', suffix='.pdf')
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(blob)
        with ThreadPoolExecutor(max_workers=min(4, len(want))) as pool:
            got = dict(zip(want, pool.map(lambda p: run_page(temp_name, p - 1, ai=True, force2=True), want)))
    finally:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
    again = {p: r for p, r in got.items() if r and not r.get('aiNeedsFull') and _page_fees(r, p) and _page_lines(r)}
    for doc, quick in todo:
        ready = [p for p in quick if p in again]
        if not ready:
            continue
        tries = [ready] + ([[p] for p in ready] if len(ready) > 1 else [])
        proved = None
        for swap in tries:
            proved = _try_pages(doc, set(swap), by_page, again)
            if proved:
                break
        if proved:
            model2 = next(iter(_page_models(again[swap[0]]) - {''}), 'the stronger model')
            # the pages' own notes ("check on the PDF: rows do not add up") no longer hold: the invoice is proved
            proved['ocrWarnings'] = [w for w in proved.get('ocrWarnings') or [] if not str(w).startswith('Read by Claude (')]
            proved.setdefault('ocrWarnings', []).append(
                'Page%s %s read again by Claude (%s): with Haiku\'s reading the invoice did not add up to its printed '
                'total — with this reading it does, to the cent' % ('s' if len(swap) > 1 else '', ', '.join(map(str, swap)), model2))
            proved['aiCrossChecked'] = sorted(swap)
            doc.clear()
            doc.update(proved)
        else:
            which = ('Pages %s were' % ', '.join(map(str, ready))) if len(ready) > 1 else ('Page %s was' % ready[0])
            doc.setdefault('ocrWarnings', []).append(which + ' read again by the stronger model and the invoice still does '
                                                     'not add up to its printed total — check the amounts on the PDF')


def _page_seconds():
    return max(30, int(os.environ.get('BM_OCR_PAGE_SECONDS') or 150))


def scan_batch(blob, pages, ocr=True, page_results=None, keep_other=False):
    from invoice_scanner import scan_pdf
    ordered_pages = list(dict.fromkeys(int(p) for p in pages))
    if len(ordered_pages) > 50:
        raise ValueError('Select at most 50 pages per batch.')
    # A failed/hung Tesseract page is terminated after 40 seconds and cannot
    # block all the other invoice pages or the browser indefinitely.
    if page_results is None:   # 1C26: the pages may also be read one by one first (cloud: one request per page)
        fd, temp_name = tempfile.mkstemp(prefix='bm_ocr_', suffix='.pdf')
        try:
            with os.fdopen(fd, 'wb') as out:
                out.write(blob)
            worker = str(Path(__file__).with_name('v46_scan_worker.py'))
            # V1C22: a page gets PAGE_SECONDS (150 s by default; BM_OCR_PAGE_SECONDS changes it). The 300 dpi re-read
            # can take a minute per page on an office laptop with four pages running at once; 40 s cut most pages off.
            # A page that still runs out of time is read once more without the re-read (the lighter first pass).
            page_seconds = max(30, int(os.environ.get('BM_OCR_PAGE_SECONDS') or 150))

            use_ai=False
            try:
                import ai_page_reader
                use_ai=ai_page_reader.enabled()
            except Exception:
                pass

            def process(page_index, light=False):
                return run_page(temp_name, page_index, light, ai=use_ai, **({'keep_other': True} if keep_other else {}))

            # Scaled budget prevents 43-page invoices being prematurely cut off after 180s.
            # A document-level deadline guarantees that All Pages returns a
            # partial, EXPLICITLY FAILED audit rather than loading forever.
            # Never label unprocessed pages as successful or complete.
            deadline = time.monotonic() + min(2400, max(300, len(ordered_pages)*45))
            page_map = {}
            # 1C23: one page per core, keeping one core for the PC (each page worker runs single-threaded Tesseract)
            workers=max(2,min(6,(os.cpu_count() or 2)-1,len(ordered_pages)))
            if _cpu_quota() is not None and _cpu_quota()<1.5:
                workers=1   # 1C26: a cloud server with one CPU (Vercel): pages one after the other finish sooner each
            full_workers=workers
            if use_ai:
                workers=max(workers,min(4,len(ordered_pages)))   # 1C57: Claude reads them; the server mostly waits (4: the AI service's per-minute limit)
            with pdf_turn.away(), ThreadPoolExecutor(max_workers=workers) as pool:      # 1D10: the pages are read by programs of their own
                waiting = iter(ordered_pages)
                running = {}
                def enqueue():
                    if time.monotonic() >= deadline:
                        return False
                    try: page_index = next(waiting)
                    except StopIteration: return False
                    running[pool.submit(process,page_index)] = page_index
                    return True
                for _ in range(workers):enqueue()
                try:
                    import scan_progress as _sp
                except ImportError:
                    _sp = None
                if _sp:_sp.tell('ocr',0,len(ordered_pages))
                while running:
                    remaining=max(0,deadline-time.monotonic())
                    done,_ = wait(tuple(running),timeout=remaining,return_when=FIRST_COMPLETED)
                    if not done:
                        # Running workers still have their own hard 40s cap.
                        # Waiting for those two bounded workers cannot hang indefinitely.
                        break
                    for future in done:
                        page_index=running.pop(future)
                        if _sp:_sp.tell('ocr',len(page_map)+1,len(ordered_pages))
                        try:page_map[page_index]=future.result()
                        except Exception as error:
                            page_map[page_index]={ 'scanAudit': {'successfulPages':0,'failedPages':1},'invoices':[],
                               'pageErrors':[{'page':page_index+1,'error':'OCR worker failed: '+type(error).__name__}] }
                        enqueue()
                # Collect bounded in-flight workers after deadline, but do not schedule more.
                for future,page_index in list(running.items()):
                    try:page_map[page_index]=future.result(timeout=page_seconds*2+20)
                    except Exception as error:
                        page_map[page_index]={ 'scanAudit': {'successfulPages':0,'failedPages':1},'invoices':[],
                            'pageErrors':[{'page':page_index+1,'error':'Batch deadline / worker: '+type(error).__name__}] }
            # 1C57: the pages Claude's reading did not prove complete — the full Tesseract reading, a few at a time
            again=[p for p in ordered_pages if (page_map.get(p) or {}).get('aiNeedsFull')]
            if again:
                with pdf_turn.away(), ThreadPoolExecutor(max_workers=max(1,full_workers)) as pool2:
                    for p,out in zip(again,pool2.map(lambda p:run_page(temp_name,p,**({'keep_other':True} if keep_other else {})),again)):
                        page_map[p]=out
            for page_index in ordered_pages:
                if page_index not in page_map:
                    page_map[page_index]={ 'scanAudit': {'successfulPages':0,'failedPages':1},'invoices':[],
                        'pageErrors':[{'page':page_index+1,'error':'BATCH_TIME_BUDGET_EXCEEDED: page was not scanned; review required'}] }
            page_results=[page_map[p] for p in ordered_pages]
        finally:
            try:os.unlink(temp_name)
            except OSError:pass
    else:
        page_results = [page_results[p] for p in ordered_pages] if isinstance(page_results, dict) else list(page_results)
    docs = OrderedDict()
    errors = []
    # pages the audited source document says are invoice pages are never folded away (see invoice_scanner.scan_pdf)
    expected_pages = set()
    try:
        import hashlib
        from v42_invoice_enrichment import mapping as _source_map
        if hashlib.sha256(blob).hexdigest() == _source_map().get('pdfSha256'):
            expected_pages = {int(k) for k in json.loads((Path(__file__).resolve().parent.parent / 'data'/'V42A_18NOV_PAGE_INVOICE_REFS.json').read_text(encoding='utf-8'))}
    except (ImportError, OSError, ValueError, KeyError):
        pass
    from invoice_scanner import repeat_page_of, same_ref, two_whole_invoices, join_loose, same_issuer, take_held
    for idx, outcome in zip(ordered_pages, page_results):
        errors.extend(outcome.get('pageErrors') or [])
        found = list(outcome.get('invoices') or [])
        # 1D03: a page without an invoice number whose charges and those of the invoice before it come to the total printed on
        # it is that invoice's next page
        for loose in outcome.get('loosePages') or []:
            if docs and not any(v.get('invoiceRef') for v in found):
                last = next((d for d in reversed(docs.values()) if d.get('invoiceRef')), None) or next(reversed(docs.values()))
                pg = dict(loose, page=idx + 1, pages=[idx + 1])
                if join_loose(last, pg):
                    for k in [k for k, d in docs.items() if d is not last and not d.get('invoiceRef') and set(d.get('pages') or [0]) <= set(last.get('pages') or [])]:
                        docs.pop(k)                          # 1D08: a page between, listed on its own until now
                    last['pages'].append(idx + 1)
                    last['fees'].extend(pg['fees'])
                    last['summary'] = pg['summary']
                    last['joinedPages'] = list(last.get('joinedPages') or []) + [idx + 1]
                    last['tableCheck'] = {'validated': True, 'total': pg['summary']['netRM'], 'reader': 'layout', 'rows': len(last['fees'])}
                    last.pop('layoutProof', None)
                    found = []
        for inv in found:
            # A source attachment with no invoice ID and no charges must NOT be
            # treated as another financial invoice in the combined output.
            if not inv.get('fees') and not inv.get('invoiceRef'):
                continue
            # V1C: nor is a page with no invoice number and not one amount (terms and conditions, a cover note whose
            # numbered clauses look like rows; its "supplier" is only a guess) — the invoice before it says so instead.
            amounts = any(f.get('netRM') is not None for f in inv.get('fees') or []) or any(
                (inv.get('summary') or {}).get(k) is not None for k in ('netRM', 'sstRM', 'grossRM'))
            if docs and not amounts and not inv.get('invoiceRef') and (idx + 1) not in expected_pages:
                last = next(reversed(docs.values()))
                last['warnings'] = list(last.get('warnings') or []) + [
                    'Page %d has no invoice number and no amount (terms / notes page) — not listed as a separate invoice; '
                    'check it if it should hold fees.' % (idx + 1)]
                continue
            if docs and repeat_page_of(next(reversed(docs.values())), inv):
                last = next(reversed(docs.values()))
                last['pages'] = list(last.get('pages') or []) + list(inv.get('pages') or [])
                last['warnings'] = list(last.get('warnings') or []) + [
                    'Page %s repeats this invoice\'s amounts (schedule / copy) — not counted again' % (idx + 1)]
                continue
            supplier = inv.get('supplierShort') or inv.get('supplier') or ''
            ref = inv.get('invoiceRef') or ''
            if ref and docs:
                last = next(reversed(docs.values()))
                if (last.get('supplierShort') or last.get('supplier') or '') == supplier and last.get('invoiceRef') != ref \
                        and same_ref(last.get('invoiceRef'), ref) and not two_whole_invoices(last, inv):
                    last['ocrWarnings'] = list(last.get('ocrWarnings') or []) + [
                        'Page %d shows the invoice number as %s — read as the same invoice (look-alike digits); check the number' % (idx + 1, ref)]
                    if (inv.get('invoiceRefShare') or 0) > (last.get('invoiceRefShare') or 0):
                        # the page that read the number more clearly names the invoice; the dict key stays
                        last['invoiceRef'], last['invoiceRefShare'] = ref, inv.get('invoiceRefShare')
                    ref = next(k for k, d in docs.items() if d is last)[1] or ref
            # Never merge records without a confirmed invoice identifier.
            key = (supplier.upper(), ref.upper()) if ref else (supplier.upper(), '', idx)
            # 1D21: the next page with the same number whose issuer was not printed or read (a letterhead on page one only), or read
            # with a letter wrong, is the next page of that invoice — it was listed as an invoice of its own
            if ref and docs and key not in docs:
                last = next(reversed(docs.values()))
                if last.get('invoiceRef') == inv.get('invoiceRef') and max(last.get('pages') or [0]) == idx \
                        and not (last.get('supplierShort') and inv.get('supplierShort')) and same_issuer(last, inv) and not two_whole_invoices(last, inv):
                    key = next(k for k, d in docs.items() if d is last)
                    if (inv.get('supplierShort') and not last.get('supplierShort')) or not last.get('supplier'):
                        for field in ('supplier', 'supplierShort', 'supplierEvidence'):
                            last[field] = inv.get(field) or last.get(field)
            if key not in docs:
                docs[key] = dict(inv)
                docs[key]['pages'] = list(inv.get('pages') or [])
                docs[key]['fees'] = list(inv.get('fees') or [])
                docs[key]['feePageAudits'] = list(inv.get('feePageAudits') or [])
                docs[key]['requiresManualFeeAudit'] = bool(inv.get('requiresManualFeeAudit'))
                docs[key]['feeSequenceAudits'] = list(inv.get('feeSequenceAudits') or [])
                docs[key]['crossPassFeeDiscrepancies'] = list(inv.get('crossPassFeeDiscrepancies') or [])
                continue
            doc = docs[key]
            if doc is not next(reversed(docs.values())) and repeat_page_of(doc, inv):       # 1D81: a copy of it further back in the PDF
                doc['pages'].extend(inv.get('pages') or [])
                doc['warnings'] = list(doc.get('warnings') or []) + ['Page %s repeats this invoice\'s amounts (schedule / copy) — not counted again' % (idx + 1)]
                continue
            doc['pages'].extend(inv.get('pages') or [])
            doc['fees'].extend(inv.get('fees') or [])
            doc['pageDates'] = list(doc.get('pageDates') or [doc.get('invoiceDate') or '']) + [inv.get('invoiceDate') or '']
            doc['tableLines'] = list(doc.get('tableLines') or []) + list(inv.get('tableLines') or [])
            doc['printedRefs'] = list(doc.get('printedRefs') or []) + list(inv.get('printedRefs') or [])
            doc['_ctx'] = list(doc.get('_ctx') or []) + list(inv.get('_ctx') or [])   # 1C53: route lines for the service codes
            doc['tablePages'] = list(doc.get('tablePages') or []) + list(inv.get('tablePages') or [])
            doc['sectionCuts'] = list(doc.get('sectionCuts') or []) + list(inv.get('sectionCuts') or [])
            doc['feePageAudits'].extend(inv.get('feePageAudits') or [])
            doc['requiresManualFeeAudit'] = bool(doc.get('requiresManualFeeAudit') or inv.get('requiresManualFeeAudit'))
            doc['ocrWarnings'] = list(doc.get('ocrWarnings') or []) + list(inv.get('ocrWarnings') or [])
            doc['feeSequenceAudits'] = list(doc.get('feeSequenceAudits') or []) + list(inv.get('feeSequenceAudits') or [])
            doc['crossPassFeeDiscrepancies'] = list(doc.get('crossPassFeeDiscrepancies') or []) + list(inv.get('crossPassFeeDiscrepancies') or [])
            if not doc.get('summary', {}).get('grossRM') and inv.get('summary', {}).get('grossRM') is not None:
                doc['summary'] = inv['summary']
            if inv.get('foreign') or doc.get('foreign'):                 # 1D03: the money is told on one page, the rate on another
                a, b = doc.get('foreign') or {}, inv.get('foreign') or {}
                doc['foreign'] = {'code': a.get('code') or b.get('code'), 'rate': a.get('rate') or b.get('rate'), 'rm': b.get('rm') or a.get('rm')}
            for field in ('origin','dest','container','invoiceDate','shipment','invoiceTerms'):
                if not doc.get(field) and inv.get(field):
                    doc[field] = inv[field]
            try:   # 1C53: the usual payment term wins over a misread one ("80 DAYS" on one page, "30 DAYS" on the next)
                from invoice_scanner import usual_term
                if doc.get('invoiceTerms') and inv.get('invoiceTerms') and not usual_term(doc['invoiceTerms']) and usual_term(inv['invoiceTerms']):
                    for k in ('invoiceTerms', 'invoiceTermType', 'invoiceTermEvidence'):
                        doc[k] = inv.get(k, doc.get(k))
            except ImportError:
                pass
            for field in ('sourceUserProjectReferences','projectCandidates'):
                refs = list(doc.get(field) or [])
                for ref_value in inv.get(field) or []:
                    if ref_value not in refs:refs.append(ref_value)
                if refs:doc[field] = refs
            doc['warnings'] = list(doc.get('warnings') or []) + list(inv.get('warnings') or [])
    invoices = list(docs.values())
    for doc in invoices:
        take_held(doc)                                               # 1D69: a page of charges between two pages of the invoice
    try:
        import header_fields
        header_fields.series_check(invoices)   # V1C22: numbers vs the supplier's other invoices in this PDF
    except Exception:
        pass
    # Revalidate at the invoice level AFTER page assembly; never interpret a
    # single page's subtotal as the complete multi-page invoice.
    try:
        from v43_invoice_quality import reference_for_pdf, audit_document
        source = reference_for_pdf(blob)
    except (ImportError, OSError, ValueError):
        source = None
        audit_document = None
    from invoice_scanner import document_table_check, reconcile_unit_price, tax_tail_fix, drop_tax_summary_rows
    for doc in invoices:
        for fee in doc.get('fees') or []:
            try:
                tax_tail_fix(fee);reconcile_unit_price(fee)     # 1C23: qty x unit price must give the amount
            except Exception:
                pass
        try:
            document_table_check(doc)        # V1C·21: rows on one page, total on the next
        except Exception as error:
            doc.setdefault('ocrWarnings', []).append('Invoice total check unavailable: ' + type(error).__name__)
        try:
            # 1C23: the table check may read the rows again — check every row once more, and drop summary lines
            doc['fees'] = drop_tax_summary_rows(doc.get('fees') or [], doc)
            proved = (doc.get('tableCheck') or {}).get('validated')
            for fee in doc['fees']:
                if not proved:tax_tail_fix(fee)      # amounts proved by the printed total are never moved
                reconcile_unit_price(fee)
            if not proved:document_table_check(doc)
        except Exception:
            pass
    # 1C85 (5): an invoice over several pages that does not add up to its printed total, with pages Haiku read alone:
    # those pages are read again by the stronger model, and its reading is used only when the invoice then adds up
    try:
        prove_with_stronger_model(blob, ordered_pages, page_results, invoices)
    except Exception as error:   # noqa: BLE001 — the first reading stays, as it was
        for doc in invoices:
            if (doc.get('tableCheck') or {}).get('validated'):
                continue
            doc.setdefault('ocrWarnings', []).append('Second reading not done: ' + type(error).__name__)
            break
    from invoice_scanner import discount_row, finish_foreign, settle_doubts
    for doc in invoices:
        try:
            settle_doubts(doc)                                       # 1D03
            discount_row(doc)                                        # 1D69
            if doc.get('foreign'):
                finish_foreign(doc)                                  # 1D03
        except Exception:
            pass
    for doc in invoices:
        if not os.environ.get('BM_KEEP_TABLE_LINES'):
            doc.pop('tableLines', None)
            doc.pop('tablePages', None)
    for doc in invoices:
        doc['pages'] = sorted(set(doc.get('pages') or []))
        doc['fees'].sort(key=lambda row: (int(row.get('page') or 0), int(row.get('lineNumber') or 0)))
        doc['sumDetectedNetRM'] = round(sum(float(f.get('netRM') or 0) for f in doc['fees']), 2)
        doc['pricedLines'] = sum(f.get('netRM') is not None for f in doc['fees'])
        doc['amountReviewNeeded'] = len(doc['fees']) - doc['pricedLines']
        # 1D21: an invoice over several pages is judged as a whole — what page one said by itself ("no total", "rows disputed")
        # stayed on it although all its rows together come to the printed total
        if len(doc['pages']) > 1:
            if (doc.get('tableCheck') or {}).get('validated') and not doc['amountReviewNeeded'] and not doc.get('crossPassFeeDiscrepancies') and not doc.get('feeSequenceAudits'):
                doc['requiresManualFeeAudit'] = False
            from invoice_scanner import invoice_quality
            invoice_quality(doc)
        # Cross-check monetary sums against the invoice's independently read
        # printed NET. A mismatch must never be marked as a complete scan.
        printed_net=(doc.get('summary') or {}).get('netRM')
        if printed_net is not None and doc['amountReviewNeeded']==0:
            try:
                if abs(doc['sumDetectedNetRM']-float(printed_net))>.02:
                    doc['requiresManualFeeAudit']=True
                    doc.setdefault('warnings',[]).append('FINANCIAL CHECK FAILED: sum of OCR fee NET differs from printed invoice NET. Do not approve without inspecting the original PDF.')
                    doc.setdefault('qualityChecks',[]).append({'code':'OCR_NET_TOTAL_MISMATCH','detail':'OCR charge sum and independently recognized invoice NET differ'})
            except (TypeError,ValueError):
                doc['requiresManualFeeAudit']=True
        if source is not None:
            audit_document(doc, source)
        refs = doc.get('sourceUserProjectReferences') or []
        doc['projectAllocationMethod'] = ('SINGLE_PROJECT' if len(refs) == 1
                else 'MULTI_PROJECT_UNALLOCATED' if refs else 'NO_PROJECT_REFERENCE')
        if len(refs) == 1 and len(doc['pages']) > 1:
            doc['shipment'] = refs[0]
        elif len(refs) > 1:
            doc['shipment'] = ''
            doc.setdefault('warnings', []).append('Multiple Book1 project references: do not duplicate the full invoice total into each project.')
        doc['scanCompleteness'] = 'REVIEW_REQUIRED' if (doc['requiresManualFeeAudit'] or doc.get('crossPassFeeDiscrepancies') or doc.get('feeSequenceAudits') or doc['amountReviewNeeded'] or
                        doc.get('sourceAuditCrossCheck', {}).get('checksFailed')) else 'CANDIDATES_REVIEW_REQUIRED'
    audits = [r.get('scanAudit') or {} for r in page_results]
    return {
        'scanAudit': {
            'selectedPages': len(ordered_pages),
            'successfulPages': sum(a.get('successfulPages', 0) for a in audits),
            'failedPages': sum(a.get('failedPages', 0) for a in audits),
            'feeCandidates': sum(a.get('feeCandidates', 0) for a in audits),
            'unverifiedAmounts': sum(a.get('unverifiedAmounts', 0) for a in audits),
            'requiresHumanReview': True,
            'executionMode': 'PARALLEL_PAGE_ISOLATION',
        },
        'pageCount': len(ordered_pages),
        'pagesScanned': [p+1 for p in ordered_pages],
        'otherPages': [{'page': idx + 1, 'kind': o['kind']} for idx, r in zip(ordered_pages, page_results) for o in (r.get('otherPages') or [])[:1]
                       if not any(idx + 1 in (d.get('joinedPages') or []) for d in invoices)],   # 1C86 (1D03: a joined page is the invoice's)
        '_pageTexts': {k: v for r in page_results for k, v in (r.get('_pageTexts') or {}).items()},   # 1C86: dropped by the server after its checks
        'invoices': invoices,
        'pageErrors': errors,
        'notice': 'Fee OCR candidates must be verified against their source PDF before final approval. No fee records were changed.'
    }
