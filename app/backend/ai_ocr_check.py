"""1C30 — AI double-check of a scanned invoice whose OCR lines do not add up.

Only when Claude is set up (ANTHROPIC_API_KEY) and only for invoices whose table check failed: the page picture goes to
Claude, which reads the charge lines and totals. Its reading is used only on proof —

  * its lines add up to its own sub-total (to the cent), and
  * that sub-total is printed on the page (the OCR text holds the same figure),

and then every line is marked "read by the AI double-check — check against the PDF". Otherwise nothing changes and a
short note says what the AI read. Invoices that already add up are never sent (no cost, no change). BM_AI_OCR_CHECK=0
turns it off.
"""
import base64
import io
import json
import os
import re
import time

MAX_PAGES = 10           # per scan: keeps the extra time and cost small
MAX_INVOICES = 8
TIME_LIMIT = 45          # 1C33: seconds for all AI double-checks of one scan together (they run at the same time)
_PROMPT = """You are reading a scanned supplier invoice (Malaysian logistics: haulage, forwarding, port charges).
Return ONLY a JSON object, no other text:
{"invoiceNumber": str, "invoiceDate": "dd/mm/yyyy (the INVOICE date, not a due date)", "currency": "MYR" or other,
 "lines": [{"description": str, "quantity": number or null, "unitPrice": number or null, "amount": number, "tax": number or null}],
 "subtotal": number, "tax": number or null, "total": number or null}
Rules: one entry per charge row of the table, in order; "amount" is the row's amount BEFORE tax (sub-total / total excl.
tax column); copy figures exactly as printed (no rounding, no guessing); leave out headings, notes, bank details and the
totals rows themselves; "subtotal" is the printed total before tax. If a figure is unreadable use null."""


def enabled():
    try:
        import ai_agent
    except Exception:
        return False
    return os.environ.get('BM_AI_OCR_CHECK', '1') != '0' and ai_agent.provider() == 'claude' and ai_agent.configured()


def _png(img, longest=1700):
    from PIL import Image
    w, h = img.size
    k = min(1.0, float(longest) / max(w, h))
    if k < 1:
        img = img.resize((int(w * k), int(h * k)), Image.LANCZOS)
    buf = io.BytesIO()
    img.convert('L').save(buf, format='PNG', optimize=True)
    return base64.b64encode(buf.getvalue()).decode()


def _read(pictures):
    import ai_agent
    content = [{'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/png', 'data': _png(p)}} for p in pictures]
    content.append({'type': 'text', 'text': _PROMPT})
    body = {'model': ai_agent.model(), 'max_tokens': 12000, 'output_config': {'effort': 'low'},
            'messages': [{'role': 'user', 'content': content}]}
    res = ai_agent._send(body, time.time() + TIME_LIMIT)
    text = ''.join(b.get('text') or '' for b in res.get('content') or [] if b.get('type') == 'text')
    m = re.search(r'\{.*\}', text, re.S)
    return json.loads(m.group(0)) if m else None


def _num(v):
    try:
        return None if v is None or v == '' else round(float(str(v).replace(',', '')), 2)
    except ValueError:
        return None


def _printed(value, text):
    """The figure is in the OCR text of the page (1,234.50 / 1234.50 / 1234,50)."""
    if value is None:
        return False
    flat = re.sub(r'(?<=\d)[ ,](?=\d{3}\b)', '', str(text or ''))
    return any(f in flat for f in ('%.2f' % value, ('%.2f' % value).replace('.', ',')))


def check_invoice(doc, pictures, text=''):
    """Returns 'adopted', 'agrees', 'noted' or 'skipped'. `text` is the OCR text of the invoice's pages."""
    reading = _read(pictures)
    if not isinstance(reading, dict) or not isinstance(reading.get('lines'), list):
        return 'skipped'
    if str(reading.get('currency') or 'MYR').upper() not in ('MYR', 'RM', ''):
        return 'skipped'
    lines = []
    for x in reading['lines'][:60]:
        if not isinstance(x, dict):
            continue
        amt = _num(x.get('amount'))
        if amt is None:
            return 'skipped'
        lines.append({'description': str(x.get('description') or '').strip()[:200], 'quantity': _num(x.get('quantity')),
                      'unitPrice': _num(x.get('unitPrice')), 'netRM': amt, 'tax': _num(x.get('tax'))})
    sub = _num(reading.get('subtotal'))
    fees = doc.get('fees') or []
    text = text or doc.get('fullText') or doc.get('textPreview') or ''
    proved = lines and sub is not None and abs(sum(l['netRM'] for l in lines) - sub) <= 0.011 and _printed(sub, text)
    doc['aiCheck'] = {'lines': len(lines), 'subtotal': sub, 'proved': bool(proved)}
    _header(doc, reading, text)
    if not proved:
        doc.setdefault('ocrWarnings', []).append(
            'AI double-check: could not prove the lines either (it read %d line(s), sub-total %s) — check against the PDF'
            % (len(lines), 'RM %.2f' % sub if sub is not None else 'unreadable'))
        return 'noted'
    ours = sorted(round(f.get('netRM') or 0, 2) for f in fees)
    if ours == sorted(l['netRM'] for l in lines):
        return 'agrees'
    if (doc.get('tableCheck') or {}).get('validated'):
        # 1C33: the OCR lines already add up to the printed total — they stay; a different AI reading is only noted
        doc.setdefault('ocrWarnings', []).append('AI double-check read the lines differently (%d line(s), sub-total RM %.2f) — '
                                                 'the OCR lines add up to the printed total and are kept; glance at the PDF' % (len(lines), sub))
        return 'differs'
    template = dict(fees[0]) if fees else {}
    new, pool = [], list(fees)
    for l in lines:
        same = next((f for f in pool if f.get('netRM') is not None and abs(f['netRM'] - l['netRM']) < 0.005), None)
        if same is not None:
            pool.remove(same)
            new.append(same)
            continue
        f = {k: v for k, v in template.items() if k not in ('warnings', 'rawText', 'evidence', 'ocrQuantity', 'ocrUnitPrice')}
        f.update({'description': l['description'] or 'Charge', 'netRM': l['netRM'], 'quantity': l['quantity'],
                  'unitPrice': l['unitPrice'], 'rawText': 'AI double-check reading',
                  'readBy': 'AI double-check',
                  'warnings': ['Read by the AI double-check (the OCR lines did not add up) — check against the PDF']})
        if l['tax'] is not None and 'sstRM' in template:
            f['sstRM'] = l['tax']
        new.append(f)
    doc['fees'] = new
    doc['tableCheck'] = dict(doc.get('tableCheck') or {}, validated=True, reader='AI double-check', total=sub, rows=len(new))
    doc.setdefault('ocrWarnings', []).append(
        'The OCR lines did not add up; the AI double-check read %d line(s) that add up to the printed sub-total RM %.2f — '
        'lines it changed are marked, check them against the PDF' % (len(new), sub))
    return 'adopted'


def _flat(t):
    return re.sub(r'\W', '', str(t or '').upper())


def _header(doc, reading, text):
    """1C33: invoice number and date — the AI's value is used only when it is printed on the page and the OCR value is
    empty or is not printed there (a misread). Each change is marked."""
    flat = _flat(text)
    ref = str(reading.get('invoiceNumber') or '').strip()
    if ref and len(_flat(ref)) >= 4 and _flat(ref) in flat and _flat(ref) != _flat(doc.get('invoiceRef')):
        old = doc.get('invoiceRef') or ''
        if not old or _flat(old) not in flat:
            doc['invoiceRef'] = ref[:60]
            doc.setdefault('ocrWarnings', []).append('Invoice number %s by the AI double-check%s — check it' % (ref[:60], ' (OCR read %s)' % old if old else ''))
    try:
        from invoice_scanner import ddmmyyyy
    except Exception:
        return
    ai = ddmmyyyy(str(reading.get('invoiceDate') or ''))
    if not ai:
        return
    printed = set()
    for m in re.finditer(r'\b\d{1,2}\s*[./-]\s*\d{1,2}\s*[./-]\s*\d{2,4}\b|\b\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]{3,9}\.?,?\s+\d{4}\b|\b\d{4}-\d{2}-\d{2}\b', str(text or '')):
        v = ddmmyyyy(m.group(0))
        if v:
            printed.add(v)
    old = doc.get('invoiceDate') or ''
    if ai in printed and ai != old and (not old or old not in printed):
        doc['invoiceDate'] = ai
        doc.setdefault('ocrWarnings', []).append('Invoice date %s by the AI double-check%s — check it' % (ai, ' (OCR read %s)' % old if old else ''))


def check(scan_result, blob, progress=None):
    """Double-check every invoice of the scan whose table did not add up. Never raises."""
    if not enabled():
        return 0
    # 1C33: every invoice is checked (OCR first, then the AI) — the ones whose lines do not add up first
    # 1C57: Claude reads the pages first now — the double-check is only for invoices Tesseract read whose rows do not
    # add up (each check is a paid call and the server waits for it)
    todo = sorted([d for d in (scan_result or {}).get('invoices') or [] if (d.get('pages') or d.get('page')) and not d.get('aiRead')
                   and not (d.get('tableCheck') or {}).get('validated')],
                  key=lambda d: bool((d.get('tableCheck') or {}).get('validated')))[:MAX_INVOICES]
    if not todo:
        return 0
    done = 0
    try:
        import invoice_memory
        pages = sorted({p for d in todo for p in (d.get('pages') or [d.get('page')]) if isinstance(p, int)})[:MAX_PAGES]
        pics = invoice_memory.page_pictures(blob, pages)
    except Exception:
        return 0
    jobs = []
    texts = scan_result.get('_pageTexts') or {}
    for d in todo:
        mine = [pics[p] for p in (d.get('pages') or [d.get('page')]) if p in pics][:3]
        if mine:
            text = '\n'.join(texts.get(p) or texts.get(str(p)) or '' for p in (d.get('pages') or [d.get('page')]))
            jobs.append((d, mine, text))
    if not jobs:
        return 0
    if progress:
        try:
            progress('AI double-check')
        except Exception:
            pass
    # 1C33: all invoices of the scan are checked at the same time, and never longer than TIME_LIMIT in total
    from concurrent.futures import ThreadPoolExecutor, wait
    pool = ThreadPoolExecutor(max_workers=min(4, len(jobs)))
    import copy
    work = [(d, copy.deepcopy(d), mine, text) for d, mine, text in jobs]      # a late answer never touches the result
    futures = {pool.submit(check_invoice, w, mine, text): (d, w) for d, w, mine, text in work}
    finished, late = wait(futures, timeout=TIME_LIMIT + 5)
    pool.shutdown(wait=False, cancel_futures=True)
    for f in finished:
        d, w = futures[f]
        try:
            outcome = f.result()
            d.clear()
            d.update(w)
            done += outcome == 'adopted'
        except Exception as exc:
            d.setdefault('ocrWarnings', []).append('AI double-check not available (%s)' % type(exc).__name__)
    for f in late:
        futures[f][0].setdefault('ocrWarnings', []).append('AI double-check skipped — it took too long; check the lines against the PDF')
    return done
