"""1C33 · Claude reads a supplier quotation when the normal reading does not add up to the printed total.

Used by the Quotation workbench ("Map supplier quote") and by Ask AI ("create a quotation from these files"). The
file itself goes to Claude: a PDF as a document, a picture as an image, an Outlook e-mail as its text plus its
attached PDFs / pictures, an Excel sheet as its cell text. Claude answers with the fee lines as JSON. The browser
uses that reading only on proof (its lines add up to a total that is printed in the file) — see quotation_workbench.js.

Only with a Claude key (ANTHROPIC_API_KEY). Nothing is stored. BM_AI_QUOTE_READ=0 turns it off.
"""
import base64
import concurrent.futures as futures
import io
import json
import os
import re
import threading
import time

ASK_LIMIT = 110          # 1D35: seconds for one answer: a long one stopped at 50 was paid for and thrown away
CHECK_LIMIT = 45         # 1D38: seconds the second reading behind the page may take
ASK_FIRST = 60           # 1D38: … for one page or a page of text; 15 more for each further one, never more than ASK_LIMIT
TIME_LIMIT = 50          # seconds — the user is waiting in the dialog
SWAP_WAIT = 4.0          # 1D08: seconds more for the second reader of a scan whose fees add up already
LOOK_TIME = 30.0         # 1D10: seconds from the start, for a page, that the second reader of a scan may take
READ_VERSION = '1D43-1'  # part of the key of a kept reading: a change in how a file is sent asks the AI again
MAX_FILE = 12 * 1024 * 1024

PROMPT = """You are reading a supplier's quotation (Malaysian logistics: forwarding, customs clearance, haulage, shipping,
port and warehouse charges) for BoilerMech. Return ONLY one JSON object, no other text:
{"supplier": "company that quotes", "quotationNo": str, "date": "dd/mm/yyyy", "currency": "MYR",
 "lines": [{"description": str, "quantity": number or null, "uom": str, "unitPrice": number or null,
            "amount": number or null, "currency": "MYR"/"USD"/..., "taxPercent": number or null,
            "optional": true/false, "note": str}],
 "subtotal": number or null, "tax": number or null, "total": number or null}
Rules:
- One entry per charge line, in printed order. Leave out headings, notes, terms, bank details and the totals rows.
- "unitPrice" is the price per unit BEFORE tax; "amount" is that line's amount BEFORE tax (unitPrice x quantity).
  If the printed amount column includes SST, still give the amount before tax and put the rate in taxPercent.
- When the quantity is printed only through the amount (e.g. "RM 54.00/m3 ... RM 162.00"), quantity = amount / unitPrice.
- A quotation may be written in sentences ("RM 3,500 per trip for delivery …, crane RM 2,800 per day"): one entry per price, named
  by the service. One price for the whole job (lump sum / all in / package) is one entry, uom "LOT", what it covers in "note" as
  "inclusive of …". An old price, a payment percentage, a cargo value or SST is not an entry.
- "optional": true for charges marked if incurred / if required / optional / as per receipt with no price / excluded.
- Copy figures exactly as printed; never guess. Unreadable figure -> null.
- "subtotal" = printed total before tax, "tax" = printed SST/tax total, "total" = printed grand total (as printed)."""


def enabled():
    try:
        import ai_agent
    except Exception:
        return False
    return os.environ.get('BM_AI_QUOTE_READ', '1') != '0' and ai_agent.configured() and ai_agent.provider() == 'claude'


def _image_type(blob):
    if blob[:8] == b'\x89PNG\r\n\x1a\n':
        return 'image/png'
    if blob[:3] == b'\xff\xd8\xff':
        return 'image/jpeg'
    if blob[:6] in (b'GIF87a', b'GIF89a'):
        return 'image/gif'
    if blob[:4] == b'RIFF' and blob[8:12] == b'WEBP':
        return 'image/webp'
    return ''


def _small_image(blob):
    """(picture, its type) for the AI: upright (the way the phone held it, a page lying on its side), the sheet alone out of a photo
    of a desk, evenly lit, and as large as the model can see it — 1D03: before, everything was made 2 000 pixels at most and
    pressed as JPEG, and a photo lying on its side stayed so."""
    try:
        from PIL import Image
        import ai_page_reader
        import io
        import page_image
        img = Image.open(io.BytesIO(blob))
        try:
            img.seek(0)
        except Exception:  # noqa: BLE001
            pass
        img = page_image.picture(img) if min(img.size) >= 500 else img.convert('RGB')
        data = ai_page_reader.encode(img, most=2.5)
        return base64.b64decode(data), ai_page_reader.media_type(data)
    except Exception:
        return blob, _image_type(blob)


MAX_PICTURES = 12        # scanned pages of one PDF sent as pictures


def _page_data(img):
    """The picture of a scanned page for the AI: upright, evenly lit, the sheet alone — or as it is when nothing is wrong with it."""
    import ai_page_reader
    import page_image
    done = {}
    try:
        new = page_image.picture(img, done)
        done.pop('exif', None)
    except Exception:  # noqa: BLE001 — the page as it is
        done = {}
    return ai_page_reader.encode(new if done else img)


def _pdf_blocks(blob):
    """A PDF for the AI. Typed pages: the PDF itself (the service reads its text exactly) and the same text with its columns kept
    apart. Scanned pages: 1D03 — the service looks at a PDF's pages at about 110 dpi, too small for the figures of a scan: each
    is sent as a picture three times as fine, upright; a mixed PDF goes page by page."""
    whole = [{'type': 'document', 'source': {'type': 'base64', 'media_type': 'application/pdf', 'data': base64.b64encode(blob).decode()}}]
    try:
        import pymupdf as fitz
        import ai_page_reader
        import page_cells
        import page_grid
        import page_image
        import quote_text_read as QT
        out, typed, pictures = [], [], 0
        with QT._turn(), fitz.open(stream=blob, filetype='pdf') as pdf:
            n = len(pdf)
            if n > 30:
                return whole
            for i, page in enumerate(pdf):
                t = page.get_text('text')
                exact = len(t.strip()) >= 50 and page_cells.genuine(page, t) or 0 < len(t.strip()) < 80 and not page_grid.pictures(page)      # 1D43: a last page with only a name on it is no scan
                if exact:
                    rows = page_cells.from_pdf(page)
                    typed.append('--- page %d of %d\n%s' % (i + 1, n, '\n'.join(r.wide for r in rows)))
                    out.append(('text', typed[-1]))
                    continue
                if not page_image.scanned(page) and not page.get_drawings() and len(t.strip()) < 5:
                    continue                                             # an empty page
                if pictures >= MAX_PICTURES:
                    return whole
                pictures += 1
                out.append(['image', i, i + 1])
            # 1D37: the pages are drawn one after another (the PDF library takes one at a time), then turned upright and pressed several
            # at a time: three photographed pages took six seconds before they were even sent
            todo = [x for x in out if x[0] == 'image']
            with futures.ThreadPoolExecutor(3) as pool:
                for k in range(0, len(todo), 3):
                    part = todo[k:k + 3]
                    for x, data in zip(part, pool.map(_page_data, [page_image.raster(pdf[x[1]]) for x in part])):
                        x[1] = data
        if not pictures:
            text = '\n\n'.join(typed)[:60000]
            return whole + ([{'type': 'text', 'text': 'The text of the same PDF, one printed line per line, its columns apart (these figures are exact):\n\n' + text}] if text else [])
        blocks = []
        for x in out:
            if x[0] == 'text':
                blocks.append({'type': 'text', 'text': 'Text of the quotation (exact), ' + x[1][4:]})
            else:
                blocks.append({'type': 'text', 'text': 'Page %d of %d (scanned):' % (x[2], n)})
                blocks.append({'type': 'image', 'source': {'type': 'base64', 'media_type': ai_page_reader.media_type(x[1]), 'data': x[1]}})
        return blocks or whole
    except Exception:  # noqa: BLE001 — the PDF as it is
        return whole


def _no_offer(data, body):
    """1D41 · our own packing list sent back with the quotation (seventeen pages of steel without one price) was sent to the AI as well, and paid
    for. Left out when the e-mail itself has the prices and the typed text of the PDF has none."""
    if not data.startswith(b'%PDF'):
        return False
    try:
        import quote_text_read as QT
        if not QT._offers(QT._latest_message(body).split('\n')):
            return False
        import pymupdf as fitz
        with QT._turn(), fitz.open(stream=data, filetype='pdf') as pdf:
            texts = [p.get_text('text') for p in pdf]
        return all(len(t.strip()) >= 50 for t in texts) and not QT.PRICED.search('\n'.join(texts)) and not re.search(r'\bquot(?:ation|e)\b|\bsebut\s*harga\b', '\n'.join(texts), re.I)
    except Exception:  # noqa: BLE001 — it is sent, as before
        return False


def _blocks_for(blob, name):
    low = (name or '').lower()
    if blob.startswith(b'%PDF'):
        return _pdf_blocks(blob)
    import supplier_document_import as sdi
    if sdi.is_tiff(blob):
        return _pdf_blocks(sdi.tiff_pdf(blob))
    if low.endswith('.txt'):                             # 1D00: the text of an e-mail or a chat message pasted
        return [{'type': 'text', 'text': 'The quotation, pasted as text:\n\n' + blob.decode('utf-8', 'replace')[:40000]}]
    if _image_type(blob):
        small, kind = _small_image(blob)
        return [{'type': 'image', 'source': {'type': 'base64', 'media_type': kind, 'data': base64.b64encode(small).decode()}}]
    import eml_files
    if eml_files.is_mail(blob, name):
        import mail_html
        import mail_parts
        msg = eml_files.read(blob, name)
        see = mail_parts.view(msg)
        by = {str(a.get('cid') or '').lower(): a for a in see['files'] if a.get('cid')}
        out, put = [], set()
        # 1D43: the message with the quotation first, each picture where it was pasted; then its files; the messages under it last, and said so
        words = 'E-mail from %s <%s>\nSent: %s\nSubject: %s\n\n' % (msg.get('from', ''), msg.get('fromEmail', ''), msg.get('sent', '') or 'not known', msg.get('subject', ''))
        at = 0
        for m in mail_html.PIC_RX.finditer(see['text'][:30000]):
            att = by.get(m.group(1).lower())
            if att is None or id(att) in put or len(put) >= 6:
                continue
            put.add(id(att))
            out.append({'type': 'text', 'text': words + mail_html.clean(see['text'][at:m.start()]) + '\n[the picture pasted here:]'})
            words, at = '', m.end()
            out.extend(_blocks_for(att.get('data') or b'', att.get('name') or ''))
        rest = mail_html.clean(see['text'][at:30000])
        if words or rest.strip():
            out.append({'type': 'text', 'text': words + rest})
        for att in [a for a in see['files'] if id(a) not in put][:max(1, 8 - len(put))]:
            data = att.get('data') or b''
            if _no_offer(data, msg.get('body') or ''):
                out.append({'type': 'text', 'text': 'Attachment (no price in it, left out here): ' + str(att.get('name') or '')[:120]})
                continue
            if len(data) < 2000 and _image_type(data):
                continue                                 # signature icons
            if data.startswith(b'%PDF') or _image_type(data):
                out.append({'type': 'text', 'text': 'Attachment: ' + str(att.get('name') or '')[:120]})
                out.extend(_blocks_for(data, att.get('name') or ''))
            elif re.search(r'\.docx$', str(att.get('name') or ''), re.I):                          # 1D43
                try:
                    import word_files
                    more = '\n'.join(ln.replace('\t', ' | ') for ln in word_files.lines(data))[:40000]
                except Exception:  # noqa: BLE001 — not a Word file that can be opened
                    continue
                if more.strip():
                    out.append({'type': 'text', 'text': 'Attachment: %s\n\n%s' % (str(att.get('name') or '')[:120], more)})
            elif re.search(r'\.(?:xlsx|xlsm|xls|csv)$', str(att.get('name') or ''), re.I):       # 1D08: a price list attached as a workbook was not shown to it
                try:
                    more = _sheet_blocks(data, att.get('name') or '')
                except Exception:  # noqa: BLE001 — not a workbook that can be opened
                    continue
                out.append({'type': 'text', 'text': 'Attachment: ' + str(att.get('name') or '')[:120]})
                out.extend(more)
        if see['newer']:
            out.append({'type': 'text', 'text': 'Newer messages over it (a price or a validity said again here replaces the one above):\n\n' + see['newer'][:4000]})
        if see['older'] and see['same']:
            out.append({'type': 'text', 'text': 'The messages under it. The one above changes some prices and says the rest remains: every other fee and price of the supplier\'s last quotation here still holds:\n\n' + see['older'][:20000]})
        elif see['older']:
            out.append({'type': 'text', 'text': 'Older messages under it, for the route, the cargo and the names only — their prices were replaced or are not the supplier\'s, take none from here%s:\n\n%s'
                        % ('' if see['told'] or see['files'] else ' unless the message above gives none', see['older'][:8000])})
        return out
    return _sheet_blocks(blob, name)


def _sheet_blocks(blob, name):
    """Excel / CSV: the cell text, row by row. 1D08: a cell left empty keeps its place between the bars (a price under "MYR" stood
    under "USD" when the empty USD cell was left out), and a price list pasted on the sheet as a picture is seen as one."""
    import supplier_document_import as sdi
    doc = sdi.extract(blob, name, store=False, with_pages=True, ai=False)
    rows, seen = [], False
    for p in doc.get('pages') or []:
        if p.get('ocr'):
            seen = True
            continue
        lines = p.get('lines') or []
        used = sorted({c.get('x0', 0) for ln in lines for c in ln.get('cells') or [] if len(ln.get('cells') or []) > 1})[:40]
        rows.append('--- ' + str(p.get('sheet') or 'page %s' % p.get('page')))
        for ln in lines:
            cells = ln.get('cells') or []
            if len(cells) < 2 and cells and cells[0].get('x0', 0) <= (used[0] if used else 0):
                rows.append(cells[0].get('t', ''))
                continue
            by = {c.get('x0', 0): c.get('t', '') for c in cells}
            rows.append(' | '.join(by.get(x, '') for x in used) if set(by) <= set(used) else ' | '.join(by.values()))
    out = [{'type': 'text', 'text': '\n'.join(rows)[:60000]}]
    if seen:
        import sheet_cells
        for n, data in sheet_cells.pictures(blob)[:3]:
            if _image_type(data):
                small, kind = _small_image(data)
                out.append({'type': 'image', 'source': {'type': 'base64', 'media_type': kind, 'data': base64.b64encode(small).decode()}})
    return out


def read(blob, name=''):
    """{'reading': {...}} — Claude's reading of the quotation, or raises ValueError."""
    if not enabled():
        raise ValueError('The AI reading needs Claude (ANTHROPIC_API_KEY)')
    if not blob or len(blob) > MAX_FILE:
        raise ValueError('File must be under 12 MB for the AI reading')
    import supplier_document_import as sdi
    if sdi.refuse(blob, name):
        raise ValueError(sdi.refuse(blob, name))
    import ai_agent
    content = _blocks_for(blob, name) + [{'type': 'text', 'text': PROMPT}]
    body = {'model': ai_agent.model(), 'max_tokens': 16000, 'output_config': {'effort': 'low'},
            'messages': [{'role': 'user', 'content': content}]}
    # 1C85 (5): the same file read again costs nothing — a reading that added up is kept (ai_answer_cache)
    import ai_answer_cache as AC
    ck = AC.key('quote_lines', READ_VERSION, body['model'], PROMPT, name.rsplit('.', 1)[-1].lower(), blob)
    kept = AC.get('quote_lines', ck)
    if kept:
        return {'reading': dict(kept, seconds=0.0, model=body['model'], cached=True)}
    started = time.time()
    res = _paid(body, started + _patience(content))
    if res.get('stop_reason') in ('max_tokens', 'refusal'):
        raise ValueError('The AI answer was cut off')
    text = ''.join(b.get('text') or '' for b in res.get('content') or [] if b.get('type') == 'text')
    reading = _object(text)
    if not isinstance(reading, dict) or not isinstance(reading.get('lines'), list):
        raise ValueError('The AI could not read fee lines from this file')
    lines = []
    for x in reading['lines'][:120]:
        if not isinstance(x, dict) or not str(x.get('description') or '').strip():
            continue
        def num(v):
            try:
                return None if v is None or v == '' else round(float(str(v).replace(',', '')), 4)
            except ValueError:
                return None
        lines.append({'description': str(x.get('description')).strip()[:200], 'quantity': num(x.get('quantity')),
                      'uom': str(x.get('uom') or '')[:30], 'unitPrice': num(x.get('unitPrice')), 'amount': num(x.get('amount')),
                      'currency': str(x.get('currency') or reading.get('currency') or 'MYR')[:3].upper(),
                      'taxPercent': num(x.get('taxPercent')), 'optional': bool(x.get('optional')),
                      'note': str(x.get('note') or '')[:160]})
    out = {k: reading.get(k) for k in ('supplier', 'quotationNo', 'date', 'currency')}
    for k in ('subtotal', 'tax', 'total'):
        try:
            out[k] = None if reading.get(k) in (None, '') else round(float(str(reading.get(k)).replace(',', '')), 2)
        except ValueError:
            out[k] = None
    out['lines'] = lines
    out['seconds'] = round(time.time() - started, 1)
    out['model'] = body['model']
    if _adds_up(out):
        AC.put('quote_lines', ck, {k: v for k, v in out.items() if k not in ('seconds', 'model')})
    return {'reading': out}


def _adds_up(out):
    """The lines read (not the optional ones) come to the printed total before tax, or to the printed total."""
    s = sum(l['amount'] for l in out.get('lines') or [] if not l.get('optional') and l.get('amount') is not None)
    for t in (out.get('subtotal'), out.get('total')):
        if t is not None and s > 0 and abs(s - t) <= max(1.0, abs(t) * 0.005):
            return True
    return False


# ── 1C85: a supplier quotation read into a Quote record (Request › Quote Data › Quote records) ──────────────────────
PROMPT_RECORD = """You are reading ONE supplier quotation sent to BoilerMech (a Malaysian boiler maker) by a forwarder, haulier or
shipping company. If the file is an e-mail thread, read the LATEST quotation in it (a requote replaces the first quote;
its rates may be in a table, in the text or in a picture). Return ONLY one JSON object, no other text:
{"supplier": "company that quotes (not BoilerMech)", "quotationNo": str, "date": "YYYY-MM-DD" or "",
 "validFrom": "YYYY-MM-DD" or "", "validUntil": "YYYY-MM-DD" or "", "validityNote": "validity as written, e.g. end of the month",
 "validityDays": number or null,
 "mode": "LCL"|"FCL"|"Land"|"Air"|"Conventional"|"Courier"|"Other", "direction": "Export"|"Import"|"Domestic",
 "term": "e.g. Door to door, DAP, CIF Port Klang, FOT", "origin": "pick-up place or port", "destination": "delivery place or port",
 "pol": "port of loading", "pod": "port of discharge", "project": "BoilerMech's project number only, such as PB0958, ST0099, MP0099T, MT0099 or PO26-0099. Never an address, a site or a mill. \"\" when no such number is written",
 "consignee": "who receives it", "contact": "BoilerMech person addressed", "payment": "credit term",
 "cargo": {"pkgs": str, "kg": number or null, "cbm": number or null, "text": "cargo description / dimensions"},
 "sstPercent": number or null, "sstNote": "what the SST is charged on, when that is only a part of the price",
 "quotedTotal": {"before": number or null, "sst": number or null, "total": number or null},
 "lines": [{"section": "the heading the fee is under, e.g. Ocean freight, Destination charges - Miri, Import handling at Port Klang, Delivery, Incidental charges",
            "description": str, "rate": number or null, "unit": "CBM"|"W/M"|"KG"|"TON"|"BL"|"SET"|"SHPT"|"TRIP"|"CONT"|"DAY"|"HOUR"|"LOT"|"UNIT"|"TXN"|"%",
            "qty": number or null, "min": number or null, "currency": "MYR"|"USD"|..., "exRate": number or null, "sst": true|false,
            "cond": ""|"if"|"cost"|"tba"|"incl", "alt": true|false, "kind": "freight"|"port"|"docs"|"haul"|"other",
            "includes": [str], "pctOf": "freight"|"all"|"value"|null, "fromTerms": true|false, "note": str,
            "amount": number or null, "tax": number or null}],
 "lump": true|false,
 "excludes": ["what the quotation says is NOT included"],
 "terms": "the terms and conditions in short"}
Write it short: leave out every key whose value is null, false, "", [] or {} (a missing key means exactly that), no spaces or line
breaks between the keys; "note" and "terms" only what matters, "terms" 60 words at most. "section" only on the first fee under a
heading: the fees after it stand under the same heading ("-" on a fee that stands under none again). "currency" of a fee only when
it is not MYR. "kind" only when the fee's name does not say it.
Rules:
- One line per charge, in printed order. Leave out totals rows, bank details and signatures. A packing list, a shipping
  mark or a picture of the cargo attached to the e-mail is not a quotation: no lines, supplier or route from it.
- "supplier": the company in the letterhead, the footer or the sender's signature, also one without Sdn Bhd ("… Trading", "… Transport") — never
  the company under "To" / "Quotation for", the consignee, a delivery address ("Transportation to: …") or a name in a shipping mark.
- "quotationNo": the supplier's own quotation number or reference ("Quotation No.", "Our ref", "Reference"); when the
  quotation prints none, a reference in the e-mail subject or the file name may be it (e.g. "QT-2026-0123"). Never
  BoilerMech's own PO, project or RFQ number. Its revision belongs to it ("QT-0123 (REV01)").
- "direction": "Import" for goods coming into Malaysia from abroad (also the local charges and the delivery after they
  arrive), "Export" for goods leaving Malaysia, "Domestic" within Malaysia — Peninsular Malaysia to Sabah / Sarawak /
  Labuan (or back) is Domestic even when the forwarder's form says "export". A file name or subject that says IMPORT or
  EXPORT tells it when the quotation does not.
- "rate" is the price per unit BEFORE tax. If a printed amount includes SST, give the rate before tax and sst=true.
- unit: "per m3 or MT whichever is higher", "per RT", "M3/MT", "per W/M" -> "W/M"; "per cbm" only -> "CBM"; "per shipment"/"shpt" -> "SHPT"; "per B/L" -> "BL".
- A table with a price column for each currency, container size, lorry, zone or route: each price belongs to the heading it
  is printed under (currency, size and unit from that heading); an empty cell (nothing between two bars) has no price.
- "min": the minimum charge as an AMOUNT (e.g. "MIN 1 CBM" at RM 280 per CBM -> 280; "Minimum 200" -> 200). A column
  headed "Minimum" / "Minimum Unit" gives the minimum ("50.00 SET" under it -> min 50, unit SET), never a quantity.
- A printed price of 0.00: with "as per receipt" / "at cost" -> rate null, cond "cost"; with nothing said -> rate null,
  cond "incl" (free).
- "cond": "if" for charges only when incurred / if required / if applicable / optional; "cost" for at cost / as per receipt /
  disbursement; "tba" for to be advised / TBA / price on request. A line with no price must have a cond.
- "alt": true for an alternative that is NOT in the supplier's own total (e.g. tailgate truck when the total uses the normal
  truck; "option 2" when the total takes option 1). The option the total uses is alt=false. Several totals, one for each
  option ("Normal truck – MYR 872.00 + SST = MYR 924.32", "Tailgate truck – … = MYR 1,136.32"): quotedTotal is the first,
  and the fees only in the other options are alt. A total that names its fees ("Total (10-ton lorry + crane)") makes the
  fees of the same kind it leaves out (the 3-ton lorry) alt.
- "sst": true when the quotation says SST is charged on that line (e.g. "SST 6% apply on item 3 & 4" -> only those);
  freight lines are often without SST — follow the quotation; if it does not say, use true for local charges.
- "amount": the line's own printed amount BEFORE tax when the quotation prints one (e.g. 2.03 RT x 54.00 = 109.62 -> 109.62);
  "tax": the tax printed for that line (e.g. 6.58). null when not printed. A printed tax above 0 means sst=true, whatever
  its tax code says (SST-NA with a tax of 183.31 is taxed).
- A vehicle in the description or unit of a transport line ("1 TON", "3 ton lorry", "10 wheeler") is the lorry size,
  charged per trip: unit "TRIP", not "TON".
- A price and an amount that do not agree ("512.4 m3 @ RM 610 per RT … RM 415,044.00"): copy both exactly as printed, with "qty";
  never change one to fit the other and never change the cargo.
- SST on a part of the price only ("6% on total FOB cost @ RM 35 per RT … RM 1,076.04"): it is no fee; "sst" true on the fee, the
  printed tax in "quotedTotal"."sst" and the words in "sstNote".
- An optional fee outside the total ("Import customs clearance (Optional) … RP 40 Juta per B/L") is a line too, cond "if".
- Indonesian money: "Rp", "RP", "IDR" -> currency "IDR"; "juta" / "jt" = 1,000,000 and "ribu" / "rb" = 1,000 ("RP40 Juta" ->
  40000000); dots are thousands ("Rp 1.500.000" -> 1500000).
- The same fee and price said in the e-mail and again in its attached file is ONE line (with what the file says of it).
- Several services under one price ("inclusive of forwarding, customs, haulage, freight and delivery … per RT") are ONE line with
  "includes", not a line for each without a price.
- A line marked "applicable if any …" whose amount IS added in the printed total is cond "" (it is charged).
- "qty": how many units the line's price is for when the quotation prints it ("2 x 40HC" -> 2, "3 trips" -> 3, "crane 2 days"
  -> 2, "2.03 RT" -> 2.03); "rate" is always the price of ONE unit. A fee per container on a quotation for "2 x 40HC"
  whose total is for both containers -> qty 2. null when not printed.
- "kind": freight = sea / air / barge freight and its surcharges (BAF, bunker, LSS, CAF, GRI, PSS, war risk) and all-in or
  door-to-door rates; port = terminal (THC), port, CFS, handling, storage, gate, seal, lift on / off; docs = customs
  clearance, declarations (K1, K2, K8, K9), forwarding, permits, B/L, D/O, EDI, documentation, duties and taxes; haul =
  lorry, truck, trailer, haulage, delivery, pick-up, crane, forklift, rigging, manpower, loading / unloading, waiting, toll,
  escort; other = fumigation, insurance, cancellation, bank charges and anything else.
- Fees a quotation names without a price of their own: "included", "inclusive", "FOC", "free", "waived", "absorbed",
  "termasuk" -> a line with cond "incl" and rate null. A price that says it includes other fees ("all-in rate incl. THC
  and D/O") -> "includes": ["THC", "D/O"].
- Charges written only in the notes, remarks or terms and conditions WITH a figure ("storage after 3 free days RM 45 per
  day", "waiting time RM 80 per hour after 2 hours", "detention USD 60/day", "cancellation RM 200", "re-delivery RM 250 per
  trip") are lines too: cond "if", fromTerms true, the condition in "note". Such a charge without a figure ("subject to
  port charges", "at cost") -> cond "cost" or "tba".
- A percentage ("BAF 12% of ocean freight", "insurance 0.35% of cargo value", "fuel surcharge 10% on all charges"):
  "rate" is the percentage, unit "%", "pctOf" "freight" (of the freight), "all" (of all the other fees) or "value"
  (of the cargo value, or of an amount paid for BoilerMech: "3% administration fee" on duty / tax outlay or a
  disbursement, "(cargo value + 10%) x 0.3%" insurance).
- A discount or rebate the total takes off: a line with a minus rate (e.g. "Special discount -200.00" -> rate -200).
- Many quotations are NOT a fee list but a few sentences, a chat message or an e-mail ("We are pleased to quote RM 3,500 per
  trip for delivery from A to B by 10 ton lorry inclusive of toll. Crane RM 2,800 per day. Unloading by others."). Read
  them the same way, sentence by sentence: every price with the words that say what it is for — before it ("documentation
  fee RM 150") or after it ("RM 3,500 for delivery …"); name the fee by the service ("Delivery A to B, 10 ton lorry"),
  never by the sentence's filler ("We are pleased to quote"). Several prices in one sentence are several lines.
- "lump": true when ONE price is for the whole job — "lump sum", "package price", "all in", "total cost … which includes",
  "our price for the above job is", "harga pakej / pukal / borong", or a single price that covers several services. It is
  then ONE line: unit "LOT" (keep "TRIP" / "CONT" when the price is said per trip or container and "lump" false), what it
  covers in "includes" (each service, also from "scope of work" lists and "inclusive of …" said in another sentence), and
  never invented prices for its parts. Prices for extra work beside it ("additional day RM 6,000") stay lines with cond "if".
- When the quotation gives one price AND its break-down with prices that add up to it, the lines are the break-down, the
  price is "quotedTotal", and "lump" is false.
- Not fees: SST amounts, totals, an old price ("previously RM 2,500", "was RM 2,400", "normal price"), your own calculation of
  a rate already read ("8 CBM would cost RM 1,920"), the cargo value, a credit or liability limit, percentages of payment
  terms ("50% upon confirmation"), the amount in words, PO / phone numbers. "RM4.5k" is 4,500.
- The same service quoted for several sizes ("20ft RM 550, 40ft RM 620"; "3 ton RM 950 / 10 ton RM 1,350"; "+100kg …, +300kg …")
  is one line for each size: the first, or the size of this cargo, alt=false, the others alt=true.
- A haulier's price list of lorries (a column "Type of lorry", "Lorry size" or "Capacity" with "40 ft, below 22T", "10T, 24ft"; or the lorries as
  column headings): mode "Land", one line for EACH lorry with its size as printed in the description, the length and the tonnage ("Lorry 40 ft, below
  22T", "Low loader 35T, 40ft") — never in "note". A paper for one low loader: the line is named "Low loader", not "Lorry", wherever the word stands. A size can be broken over two lines of its cell; "Low loader" / "Cargo" can stand in another
  column. Unit "TRIP", the first alt=false, the others alt=true, no "quotedTotal" (a "Total" column beside one trip is none). Each price belongs
  to the lorry on its own printed line.
- The trip of such a list: "origin" and "destination" are the town and the state, from the From and To columns, "From: … To: …" under the item or the
  title ("TRANSPORTATION : EXAMPLE TOWN, PERAK (PB0958)"); the customer named there goes into "consignee". BoilerMech's own address as one end is
  "Boilermech, Subang". "project" is the code in the title or beside "Project code" ("PB 0958" -> "PB0958"). "Term : 30 days" beside the date
  is "payment", not the validity. Prices for several destinations: the one of the title or the first is the destination; the lines of the others say
  "to <town>" at the end of their description ("Lorry 10T to Taiping, Perak"), those that start somewhere else "from <town>" ("Lorry 10T from Rawang to
  Taiping"), and are alt.
- A price for several lorries together ("2 x 10 ton lorry RM 2,600") keeps the number in its description ("2 x 10 ton lorry"), no "qty"; said for each of
  them ("RM 1,300 each") it is "qty" 2. A lorry whose price is to be advised is a line without "rate", cond "tba". "KM", "Distance", "Days" are no prices.
- Extra pick-up or drop points, waiting, overnight, labour, a cancelled trip: cond "if", with the lorry they are for ("Additional pick up point, 40ft
  lorry"). "The price does not include tax", "subject to SST 6%", "revised subject to SST 6%": sst true on every price, "sstPercent" 6.
- Ticks, circles and handwriting on the paper are the reader's own marks: no price and no name from them. A printed price with a line drawn through it
  stays, its "note" says "crossed out on the paper".
- A price that is for one container size, or for LCL beside container prices, says so in its description: "Ocean freight (40HC)",
  "THC (20GP)", "CFS charges (LCL)", also when the size stands only in the unit ("per 40'HC"), the column heading or the heading
  above the fees. A quotation that is wholly for one size keeps it in cargo "text" ("2 x 40HC").
- "by others", "by consignee", "by your side", "on your account", "not our scope" -> "excludes".
- "4 workers x RM 180 per day x 3 days": rate 180, unit "DAY", qty 12, amount 2160. "12 x RM 95": qty 12, rate 95.
- "excludes": what the quotation says it does not include ("Excludes duties and taxes, insurance, storage", "tidak
  termasuk …"), each as a short name.
- Malay words: sebut harga = quotation; sah sehingga / sah hingga / tempoh sah = valid until / validity; termasuk =
  included; tidak termasuk / kecuali = not included; sehala = one way; sehari = per day; sejam = per hour; setrip /
  satu trip = per trip; tan = ton; caj = charge; upah = fee; kos = cost; mengikut resit = as per receipt (cond "cost");
  jika perlu / jika ada = if incurred (cond "if"); jumlah = total; jumlah besar = grand total; cukai = tax.
- "quotedTotal": the totals exactly as printed — "total" the final amount payable incl. tax (check it against the amount in
  words when there is one), "before" the total before tax, "sst" the tax. Do not compute them.
- Dates: "date" is the quotation date; when none is printed, the date the e-mail with the latest quotation was sent
  ("Sent:" of that message). "validFrom" is when the rates start if stated (e.g. "valid on 1st Nov to 30th Nov" -> 1 Nov),
  else the quotation date. "validUntil": the end date if stated ("valid till 30-11-2026", "Expiration Date: 23/11/2026",
  "until end November 2026" -> 2026-11-30, "end of the month of the quotation date" -> the last day of that month).
  "validityDays": when the validity is a period ("valid for 90 days", "validity 30 days", "2 weeks" -> 14, "1 month" -> 30),
  else null. If several validities are written, take the one for the whole quotation (or the shortest). Never invent one:
  no validity written -> validUntil "" and validityDays null, validityNote "not stated".
- Copy figures exactly as printed; never guess. Unreadable -> null. Dates as YYYY-MM-DD (dd/mm/yyyy is day first)."""

PROMPT_RECHECK = """Check your reading against the quotation once more. {why}
Look again, line by line: the printed grand total (and the amount in words), each line's unit (per W/M, per CBM, per B/L,
per shipment, per trip — a lorry size such as "1 TON" is per trip), the quantity priced ("2 x 40HC" is qty 2, the rate the
price of one), percentages (unit "%" and what they are of), each minimum charge, which lines carry SST (a printed tax
amount means SST), lines marked if incurred / at cost / included / alternative, charges written in the notes or terms,
and lines you may have missed or read twice.
If every figure, unit and line stays exactly as you gave it, answer only {{"same": true}}. Otherwise answer with the complete corrected JSON
object only, in the same form."""


def _patience(content):
    """1D38 · how long the answer about this file may take: longer for more pages, so nobody waits two minutes for one page."""
    pages = sum(1 for b in content if b.get('type') == 'image') + sum(len(b.get('text') or '') for b in content if b.get('type') == 'text' and not b['text'].startswith('You are reading')) // 4000
    return min(ASK_LIMIT, ASK_FIRST + 15 * max(0, pages - 1))


def _paid(body, deadline):
    """1D35 · one question to Claude: waited for until it answers (an answer nobody waits for costs the same), never sent a second time
    only because it was slow."""
    import ai_agent
    ai_agent._UNTIL.most = ASK_LIMIT
    try:
        return ai_agent._send(body, deadline)
    finally:
        ai_agent._UNTIL.most = None


def _object(text):
    """The JSON object of an answer, or None. 1D08: words after it, a comma too many or a line break inside a text do not lose it."""
    at = text.find('{')
    if at < 0:
        return None
    raw = text[at:]
    for t in (raw, re.sub(r',(\s*[}\]])', r'\1', raw)):
        try:
            return json.JSONDecoder(strict=False).raw_decode(t)[0]
        except ValueError:
            continue
    return None


_TOOK = threading.local()        # 1D11: seconds of each question to Claude for this file, told with the answer


def _ask(body, deadline, first=None):
    """The answer as an object. 1D08: one that cannot be read, or stopped half way, is asked for once more when there is time."""
    began = time.time()
    try:
        return _ask_once(body, deadline, first)
    except ValueError:
        if time.time() - began > 15 or deadline - time.time() < 20:
            raise
    return _ask_once(body, deadline, first)


def _ask_once(body, deadline, first=None):
    began = time.time()
    res = _paid(body, max(deadline, began + (_patience(body['messages'][0]['content']) if first is None else 45)))
    _TOOK.__dict__.setdefault('ai', []).append(round(time.time() - began, 1))
    if res.get('stop_reason') in ('max_tokens', 'refusal'):      # 1D03: a list of fees cut off in the middle is not the quotation
        raise ValueError('The AI answer was cut off')
    text = ''.join(b.get('text') or '' for b in res.get('content') or [] if b.get('type') == 'text')
    r = _object(text)
    if r is None:
        raise ValueError('The AI could not read this quotation')
    if first is not None and isinstance(r, dict) and r.get('same') is True and 'lines' not in r:
        return first, text                                     # 1D10: looked again, nothing changes: said in a word instead of the whole answer
    if not isinstance(r, dict) or not isinstance(r.get('lines'), list):
        raise ValueError('The AI could not read the rates of this quotation')
    return r, text


def _second_look(blob, name, content):
    """1D03: a scan has no text of its own to check the AI's figures with. Tesseract reads it as well, while the AI does (another
    thread); what it saw is only compared. → a function: the result, or None (no scan, not ready in time, nothing read)."""
    if os.environ.get('BM_QUOTE_SECOND_LOOK', '1') == '0' or not any(b.get('type') == 'image' for b in content):
        none = lambda wait: None          # noqa: E731
        none.settled, none.quick, none.done = (lambda rec, wait: False), (lambda: None), (lambda: None)
        return none
    box = {}
    once, stop, go = threading.Event(), threading.Event(), threading.Event()

    def run():
        import ocr_timeouts
        import quote_text_read as QT
        ocr_timeouts.HALT.now = stop
        try:                                                              # 1D11: each picture once first …
            from PIL import Image
            box['quick'] = QT.quick_look([Image.open(io.BytesIO(base64.b64decode(b['source']['data']))).convert('RGB') for b in content if b.get('type') == 'image'])
        except Exception:  # noqa: BLE001
            box['quick'] = None
        once.set()
        # … and thoroughly only when that left something open. 1D12: it was begun at once and stopped later — what was left of it held the
        # processor and the PDF reader for the next file (a quotation read in four seconds took fifteen)
        go.wait(TIME_LIMIT * 1.6)
        try:
            box['got'] = QT.second_look(blob, name) if go.is_set() and not stop.is_set() else None
        except Exception:  # noqa: BLE001 — no Tesseract here, nothing read
            box['got'] = None
    t = threading.Thread(target=run, daemon=True)
    t.start()

    def result(wait):
        began = time.time()
        if wait > 0:
            go.set()
        elif not go.is_set():
            return None
        t.join(max(0.0, wait))
        if time.time() - began > .05:
            _TOOK.look = round(getattr(_TOOK, 'look', 0) + time.time() - began, 1)
        return box.get('got')

    def settled(rec, wait):
        """True when the quick reading has every price where Claude read it: the thorough one stops."""
        began = time.time()
        once.wait(max(0.0, wait))
        if time.time() - began > .05:
            _TOOK.look = round(getattr(_TOOK, 'look', 0) + time.time() - began, 1)
        try:
            import quote_text_read as QT
            if box.get('quick') and QT.confirms(box['quick'], rec):
                stop.set()
                return True
        except Exception:  # noqa: BLE001
            pass
        return False
    result.settled = settled
    result.quick = lambda: box.get('quick') if once.is_set() else None
    result.done = stop.set
    return result


def _asked_again(bad, gone):
    """What a second reader of a scan reads differently, for the AI to look at again."""
    out = []
    if bad:
        out.append('A second reader of this scan reads these prices differently — look at each figure again, digit by digit, and give what is printed: ' + '; '.join(
            '"%s": you read %s%s' % (u['text'], u['amount'], ', the other reader ' + ' / '.join(u['other']) if u.get('other') else '') for u in bad[:8]) + '.')
    if gone:
        out.append('It also saw these charges, which are in none of your lines: ' + '; '.join('"%s" %s' % (u['text'], u['amount']) for u in gone[:6]) + '. Add each one that is printed there.')
    return ' '.join(out)


def settled(rec, own=None):
    """1D35 · nothing is left to ask: the fees come to the printed total to the cent, and no price stands beside them unread or in doubt.
    1D36: own (the file's own text): a price written there that is in no fee — a charge in the terms — is something left to ask."""
    import quote_text_read as QT
    if not [l for l in rec.get('lines') or [] if l.get('rate')] or not QT.exact(rec) or any(rec.get(k) for k in ('unsure', 'unread', 'unprinted', 'blur')):
        return False
    if any(l.get('uom') == 'SHPT' and (l.get('qty') or 0) > 1 for l in rec['lines']):      # "THC 685.00 x 3": three of what is not printed
        return False
    return not own or not _forgotten(own.get('text') or '', rec)


def _forgotten(text, rec):
    """The prices of the text in none of the fees, without the ones that are no fee: the totals, an option's own total written as a sum
    ("RM 1,072.00 + SST 6% = RM 1,136.32"), a date after somebody's initials ("RM 21.09.26")."""
    import quote_text_read as QT
    qt = [v for v in (rec.get('quotedTotal') or {}).values() if v]
    out = []
    for u in QT.left_over(text, rec):
        t, v = str(u.get('text') or ''), re.sub(r'[^\d.]', '', str(u.get('amount') or ''))
        v = float(v) if re.fullmatch(r'\d+(?:\.\d+)?', v) else None
        if v is not None and any(abs(v - q) < .006 for q in qt) or re.search(r'\+\s*(?:\d+\s*%\s*)?S\.?S\.?T\b[^=]*=', t, re.I) or re.search(r'\b\d{1,2}\.\d{1,2}\.\d{2,4}\b', t):
            continue
        out.append(u)
    return out


HEAD = ('supplier', 'quoteRef', 'quoteDate', 'validUntil', 'validityDays', 'origin', 'destination')
PROMPT_HEAD = """The text of a supplier's quotation to BoilerMech (Malaysia). Return ONLY one JSON object:
{"supplier": "company that quotes, never BoilerMech", "quotationNo": str, "date": "YYYY-MM-DD", "validUntil": "YYYY-MM-DD", "origin": "pick-up place or port",
 "destination": "delivery place or port"}
Leave out what the text does not say. Never guess. Dates are day first."""


def _head(own, name):
    """1D36 · the fees are proven, only the supplier or the route is not: that alone is asked, with the text alone (a tenth of a full reading)."""
    import ai_agent
    body = {'model': ai_agent.model(), 'max_tokens': 3000, 'output_config': {'effort': 'low'}, 'messages': [{'role': 'user', 'content': [
        {'type': 'text', 'text': 'File name: %s\n\n%s\n\n%s' % (re.sub(r'\s+', ' ', str(name))[:160], str(own.get('text') or '')[:12000], PROMPT_HEAD)}]}]}
    res = _paid(body, time.time() + 30)
    r = _object(''.join(b.get('text') or '' for b in res.get('content') or [] if b.get('type') == 'text'))
    return record_from(r) if isinstance(r, dict) else {}


def _picture(block):
    from PIL import Image
    return Image.open(io.BytesIO(base64.b64decode(block['source']['data']))).convert('RGB')


def _squares(block):
    w, h = _picture(block).size
    return -(-w // 28) * -(-h // 28)


def _said_in_mail(blob, name, blocks):
    """1D36 · an e-mail whose own words prove its fees: the pictures in it are the sender's logo and signature, not the quotation. A
    picture of the size of a page or a table may be a newer one: then the pictures are looked at."""
    import eml_files
    import quote_text_read as QT
    if not eml_files.is_mail(blob, name) or any(_squares(b) > 2000 for b in blocks if b.get('type') == 'image'):
        return False
    body = eml_files.read(blob, name).get('body') or ''
    own = QT.exact_look(body.encode('utf-8'), 'mail.txt') if body.strip() else None
    return bool(own) and settled(own['mine'], own)


def _mail_told(blob, name):
    """{'mail': what of the e-mail was read} for an e-mail, else {}."""
    import eml_files
    try:
        if not eml_files.is_mail(blob, name):
            return {}
        import mail_parts
        msg = eml_files.read(blob, name)
        return {'mail': {**mail_parts.told(msg), 'several': [{k: x[k] for k in ('name', 'ref')} for x in mail_parts.several(msg)]}}
    except Exception:  # noqa: BLE001 — only said beside the reading
        return {}


_WARM = threading.Lock()


def warm():
    """1D44 · a server that has just started reads its first quotation two seconds slower than the next: its readers are loaded then. Quote Data asks
    for it while the person is still choosing the file. → seconds it took (0: warm already)."""
    if not _WARM.acquire(blocking=False):
        return 0.0
    if warm.done:
        _WARM.release()
        return 0.0
    t0 = time.time()
    try:
        import pymupdf as fitz
        import quote_text_read as QT
        with fitz.open() as pdf:
            page = pdf.new_page()
            for i, row in enumerate((('QUOTATION', '', '', ''), ('Description', 'Unit', 'Qty', 'Rate (RM)'), ('Ocean freight Port Klang to Kuching', 'container', '1', '100.00'), ('Documentation fee', 'set', '1', '50.00'), ('Total', '', '', '150.00'))):
                for j, t in enumerate(row):
                    page.insert_text((50 + 150 * j, 80 + 20 * i), t)
            blob = pdf.tobytes()
        import ai_usage      # noqa: F401
        _mail_told(blob, 'warm.pdf')
        _blocks_for(blob, 'warm.pdf')
        own = QT.exact_look(blob, 'warm.pdf')
        if own:
            settled(QT.read(blob, 'warm.pdf', doc=own['doc'])['record'], own)
        import ai_agent, ai_answer_cache, ai_page_reader, eml_files, page_image, price_scope, route_side      # noqa: E401, F401
        warm.done = True
    except Exception:  # noqa: BLE001 — the first quotation is only slower
        pass
    finally:
        _WARM.release()
    return round(time.time() - t0, 2)


warm.done = False


def read_saving(blob, name='', later=False, split=False):
    """1D36 · right, quick, and for as little credit as the file allows. Two ways, never one after the other in vain:
      · a file with its own text whose fees the system can prove (they come to the printed total to the cent, every price is in a fee):
        the system's reading, in less than a second, without credit;
      · everything else — a scan, a photo, no printed total, anything left open: straight to the strong model, checked as before.
    'cost': the calls of this file and what they came to in US$.
    split (1D43): the page can take the quotations of one e-mail apart (mail.several): nothing is read then, only their names are told."""
    import ai_agent
    import ai_usage
    import quote_text_read as QT
    if not blob or len(blob) > MAX_FILE:
        raise ValueError('File must be under 12 MB for the AI reading')
    import supplier_document_import as sdi
    if sdi.refuse(blob, name):
        raise ValueError(sdi.refuse(blob, name))
    began = time.time()
    ai_usage.begin()
    mail = _mail_told(blob, name)
    said = lambda out, ok: {**out, **mail, 'settled': ok, 'cost': ai_usage.spent(), 'seconds': round(time.time() - began, 1)}      # noqa: E731
    if split and mail and mail['mail']['several']:
        return said({'record': {'lines': []}}, False)                    # each is read for itself: the page asks for them one after another
    blocks = own = mine = None
    try:
        blocks = _blocks_for(blob, name)
        # (a scan is not read by Tesseract first: that takes ten seconds a page)
        own = None if any(b.get('type') == 'image' for b in blocks) and not _said_in_mail(blob, name, blocks) else QT.exact_look(blob, name)
        mine = QT.read(blob, name, doc=own['doc']) if own else None
    except Exception:  # noqa: BLE001 — a file only Claude can read
        pass
    if mail and mail['mail']['shut'] and not mail['mail']['from'] and not (mine and [l for l in mine['record'].get('lines') or [] if l.get('rate')]):
        x = mail['mail']['shut'][0]                                      # 1D43: the quotation is in a file nobody can open: said at once, the AI not asked
        raise ValueError('“%s” in this e-mail: %s' % (x['name'], x['why']))
    import quote_lorry
    proven = bool(mine) and (settled(mine['record'], own) or quote_lorry.sure(mine['record'], (own or {}).get('text')))      # 1D45: a typed list of lorries has no total
    ai = enabled() and not ai_agent.paused()
    if proven:
        r = mine['record']
        if ai and not all(r.get(k) for k in ('supplier', 'origin', 'destination')):
            try:
                more = _head(own, name)
                r.update({k: more[k] for k in HEAD if not r.get(k) and more.get(k)})
            except Exception:  # noqa: BLE001 — the person types it
                pass
        return said(mine, True)
    if not ai:
        if mine:
            return said(mine, False)
        raise ValueError('The AI reading needs Claude (ANTHROPIC_API_KEY)')
    try:
        got = read_record(blob, name, blocks=blocks, own=own, later=later)
    except Exception:  # noqa: BLE001 — the system's reading stands
        if mine and [l for l in mine['record'].get('lines') or [] if l.get('rate')]:
            return said(mine, False)
        raise
    quote_lorry.name_the_lorry(got['record'], (own or {}).get('text') or ((mine or {}).get('record') or {}).get('_text') or '')      # 1D47: "Lorry RM 3,300" of a paper that says low loader
    got['record']['project'] = QT.quote_project_clean(got['record'].get('project'))      # 1D64 (asked): PB0958, ST0099 …, never an address or a site
    if not got['record']['project']:                                     # 1D63: the paper has it and the model did not say it, or only the name of the file does
        import quote_project
        doc = (own or {}).get('doc') or {}
        got['record']['project'] = QT.project_said(doc, name) or quote_project.find((own or {}).get('text') or '', doc.get('subject'), [name])
    return said(got, settled(got['record']) or bool(got.get('seen')))


def _compared(other, quick, r):
    """(prices the second reader of a scan reads differently, charges it sees that are in no fee), for fees no total proves."""
    import quote_text_read as QT
    turned, left = QT.crossed(other, r)                              # 1D24: line by line, as for a file with its own text
    a, g = QT.against(other, r) + QT.other_basis(other, r), QT.missed_in(quick, other, r)
    return a + [x for x in turned if x['text'] not in {y['text'] for y in a}], g + [x for x in left if x['amount'] not in {y['amount'] for y in g}]


def _misplaced(other, r):
    """The same for fees that come to the printed total: 1D08 — two prices that changed places add up as well."""
    import quote_text_read as QT
    a, g = QT.uncounted(other, r)
    a = a + [x for x in QT.swapped(other, r) if x['text'] not in {y['text'] for y in a}]
    return a + [x for x in QT.crossed(other, r)[0] if x['text'] not in {y['text'] for y in a}], g


def check_again(blob, name, rec):
    """1D37 · the thorough second reading of a scan (Tesseract, ten seconds a page, no credit), asked for by the page after it has shown
    Claude's reading: {'checked', 'unsure', 'unread', 'blur'} — what the two read differently, to be marked on the form."""
    if not isinstance(rec, dict) or not isinstance(rec.get('lines'), list) or not all(isinstance(l, dict) for l in rec['lines']):
        raise ValueError('The reading to check is missing')
    rec = {**rec, 'lines': rec['lines'][:200], 'check': rec.get('check') if isinstance(rec.get('check'), dict) else {}}
    import ocr_timeouts
    import quote_pages
    stop = threading.Event()
    clock = threading.Timer(CHECK_LIMIT, stop.set)
    clock.daemon = True
    clock.start()
    ocr_timeouts.HALT.now, quote_pages.ONCE.on = stop, True
    try:
        return _checked(blob, name, rec, stop)
    finally:
        clock.cancel()
        ocr_timeouts.HALT.now, quote_pages.ONCE.on = None, False


def _checked(blob, name, rec, stop):
    import quote_text_read as QT
    other = QT.second_look(blob, name)
    if not other or stop.is_set():                                    # half a page read is no second opinion
        return {'checked': False}
    if QT.exact(rec):
        bad, gone = _misplaced(other, rec)
    else:
        try:
            quick = QT.quick_look([_picture(b) for b in _blocks_for(blob, name) if b.get('type') == 'image'])
        except Exception:  # noqa: BLE001
            quick = None
        if stop.is_set():
            quick = None
        bad, gone = _compared(other, quick, rec)
    said = {v for u in bad for v in u.get('other') or []}                # the figure is said beside its fee already
    gone = [u for u in gone if u.get('amount') not in said]
    return {'checked': True, 'unsure': bad[:12], 'unread': gone[:12], 'blur': bool((bad or gone) and other.get('blur'))}


def read_record(blob, name='', blocks=None, own=None, later=False):
    """{'record': {...}} — a quote record draft read by Claude from the supplier's file (nothing is stored).
    1C85 (second round): what was read is checked against the supplier's own printed total — the printed line amounts and
    taxes correct a unit, a minimum or an SST flag read wrong; when it still does not add up, Claude reads it once more,
    told what does not add up, and the reading that adds up is kept. The validity period becomes an end date."""
    if not enabled():
        raise ValueError('The AI reading needs Claude (ANTHROPIC_API_KEY)')
    if not blob or len(blob) > MAX_FILE:
        raise ValueError('File must be under 12 MB for the AI reading')
    entered = time.time()
    import ai_agent
    # 1C93: the file's name too — it often carries the quotation's reference or IMPORT / EXPORT
    named = [{'type': 'text', 'text': 'File name: ' + re.sub(r'[\r\n]+', ' ', str(name))[:160]}] if str(name or '').strip() else []
    content = named + (blocks or _blocks_for(blob, name)) + [{'type': 'text', 'text': PROMPT_RECORD}]
    body = {'model': ai_agent.model(), 'max_tokens': 16000, 'output_config': {'effort': 'low'},
            'messages': [{'role': 'user', 'content': content}]}
    # 1C85 (5): the same quotation scanned again costs nothing — the AI's reading that added up to the supplier's own
    # total is kept (ai_answer_cache) and made into the record again with today's rules; one that did not is asked again
    import ai_answer_cache as AC
    ck = AC.key('quote', READ_VERSION, body['model'], PROMPT_RECORD, PROMPT_RECHECK, name.rsplit('.', 1)[-1].lower(), blob)
    kept = AC.get('quote', ck)
    if isinstance(kept, dict):
        rec = _put_right(reconcile(record_from(kept, True)), kept.get('_put'))
        if rec.get('check', {}).get('ok'):
            if own:
                _missed_extras(rec, own)
            rec.update({k: v for k, v in (kept.get('_said') or {}).items() if v})      # 1D08: what was to be checked still is
            return {'record': rec, 'seconds': 0.0, 'model': body['model'], 'rounds': 0, 'cached': True, 'later': bool(kept.get('_later'))}
    started = time.time()
    _TOOK.ai, _TOOK.look = [], 0
    look = _second_look(blob, name, content)
    r, text = _ask(body, started + TIME_LIMIT)
    rec = reconcile(record_from(r, True))
    raw = r
    rounds = 1
    spare = first = None                                              # the reading of the two that was not taken
    # 1D37: "near enough" (within half a per cent, for a supplier's own rounding) is not near enough for a scan: a freight read RM 30 too high passed
    off = lambda x: abs((x.get('check') or {}).get('diff') or 0)      # noqa: E731
    near = any(b.get('type') == 'image' for b in content) and rec.get('check', {}).get('theirs') is not None and off(rec) > 1.0
    if (not rec.get('check', {}).get('ok') or near) and time.time() - started < TIME_LIMIT * 0.55:
        why = rec.get('check', {}).get('why') or 'Your fees are %.2f away from the printed total: a figure is misread, or a fee is missing.' % off(rec)
        body['messages'] = [{'role': 'user', 'content': content}, {'role': 'assistant', 'content': text[:20000]},
                            {'role': 'user', 'content': PROMPT_RECHECK.format(why=why)}]
        try:
            r2, _ = _ask(body, started + TIME_LIMIT * 1.6, r)
            rec2 = reconcile(record_from(r2, True))
            rounds = 2
            spare = rec2
            if rec2.get('check', {}).get('ok') and not (near and off(rec2) >= off(rec)) or abs(rec2.get('check', {}).get('diff') or 1e9) < abs(rec.get('check', {}).get('diff') or 1e9):
                spare, rec, raw, first = rec, rec2, r2, r
            else:
                first = r2
        except Exception:   # noqa: BLE001 — the first reading is kept
            pass
    # 1D03: a scan — every price that no printed total proves is compared with what Tesseract read; where the two differ the AI looks
    # again, and what it still reads differently is shown to be checked
    import quote_text_read as QT
    scan = any(b.get('type') == 'image' for b in content)
    # 1D11: one quick reading of the scan with every price on its own fee's line settles it; else the thorough one as before
    # 1D37: later — the page shows the reading as soon as Claude has it and asks for the thorough comparison afterwards (check_again); before,
    # the person waited for it, eight seconds with a total that adds up and twenty to forty without one
    held = later and scan and bool((rec.get('check') or {}).get('ok'))
    seen = scan and look.settled(rec, (.1 if QT.exact(rec) else 2.0) if held else min(12.0, max(3.0, started + TIME_LIMIT - time.time())))
    held = held and not seen
    if seen or held:
        pass
    elif scan and not QT.exact(rec):
        # 1D10: the second reader began with the AI, about ten seconds a page: it is waited for that long, not for as long as it takes
        pages_ = sum(1 for b in content if b.get('type') == 'image')
        other = look(min(TIME_LIMIT * 1.15, max(LOOK_TIME + 9.0 * (pages_ - 1), time.time() - started + 5.0)) - (time.time() - started))
        if other:
            compared = lambda r: _compared(other, look.quick(), r)      # noqa: E731
            bad, gone = compared(rec)
            if (bad or gone) and spare and spare.get('lines') and not QT.exact(spare):
                b2, g2 = compared(spare)
                if len(b2) + len(g2) < len(bad) + len(gone):               # neither comes to the printed total: the one the scan's second reader agrees with more
                    rec, raw, bad, gone = spare, first, b2, g2
            if (bad or gone) and rounds == 1 and time.time() - started < TIME_LIMIT * 0.8:
                body['messages'] = [{'role': 'user', 'content': content}, {'role': 'assistant', 'content': text[:20000]}, {'role': 'user', 'content': PROMPT_RECHECK.format(why=_asked_again(bad, gone))}]
                try:
                    r2, _ = _ask(body, started + TIME_LIMIT * 1.6, r)
                    rec2 = reconcile(record_from(r2, True))
                    b2, g2 = compared(rec2)
                    rounds = 2
                    if rec2.get('lines') and (QT.exact(rec2) or len(b2) + len(g2) <= len(bad) + len(gone)):
                        rec, raw, bad, gone = rec2, r2, b2, g2
                except Exception:   # noqa: BLE001 — the first reading is kept
                    pass
            if bad:
                rec['unsure'] = bad
            if gone:
                rec['unread'] = gone
            if (bad or gone) and other.get('blur'):
                rec['blur'] = True
    elif scan and len([l for l in rec.get('lines') or [] if l.get('rate')]) > 1:
        # 1D08: the total proves the figures, not that each stands on its own fee: two prices that changed places add up as well
        other = look.quick()
        both = lambda r: _misplaced(other, r)      # noqa: E731
        turned, gone = both(rec) if other else ([], [])
        if turned or gone or not other or other.get('blur'):               # 1D12: said by the quick reading: the thorough one has the last word
            other = look(min(LOOK_TIME if turned or gone else 2 * SWAP_WAIT, started + TIME_LIMIT * 1.15 - time.time())) or other
            turned, gone = both(rec) if other else ([], [])
        if turned or gone:
            if rounds == 1 and time.time() - started < TIME_LIMIT * 0.8:
                body['messages'] = [{'role': 'user', 'content': content}, {'role': 'assistant', 'content': text[:20000]}, {'role': 'user', 'content': PROMPT_RECHECK.format(why=_asked_again(turned, gone))}]
                try:
                    r2, _ = _ask(body, started + TIME_LIMIT * 1.6, r)
                    rec2 = reconcile(record_from(r2, True))
                    rounds = 2
                    if QT.exact(rec2):
                        rec, raw = rec2, r2
                        turned, gone = both(rec2)
                except Exception:   # noqa: BLE001 — the first reading is kept
                    pass
            if turned:
                rec['unsure'] = turned
            if gone:
                rec['unread'] = gone
    # 1D00: with no printed total to prove it, the reading is checked against the quotation's own words: every price it gives
    # must be printed there, and a printed price that is in none of its fees is shown. 1D08: Excel and e-mails too, and each price
    # must stand on its own fee's line, in the currency and per the unit of its column
    own = own or None                                                      # 1D35: read already by read_saving
    if not scan and own is None:
        try:
            own = QT.exact_look(blob, name)
        except Exception:  # noqa: BLE001 — a check only
            own = None
    open_ = rec.get('check', {}).get('theirs') is None or not rec.get('check', {}).get('ok')
    text_ = ('' if seen or scan and rec.get('unread') else QT.plain_text(blob, name) or (own or {}).get('text') or '') if open_ else ''

    def doubts(r):
        gone = QT.left_out(own, r) if own else []
        more = QT.left_over(text_, r) if text_ else []
        made = QT.invented(own, r) if own else []
        no_ = QT.not_printed(text_, r) if text_ else []
        return (gone + [u for u in more if not any(u['amount'] == g['amount'] for g in gone)], no_ + [x for x in made if x not in no_], QT.apart(own, r) if own else [])
    said = _said_total(rec, own)
    if text_ or own:
        un, no, odd = doubts(rec)
        if (un or no or odd or said) and rounds == 1 and time.time() - started < TIME_LIMIT * 0.55:
            why = ' '.join(x for x in (
                said,
                'These prices you gave are printed nowhere in the quotation: ' + '; '.join(no[:6]) + '.' if no else '',
                'These printed prices are in none of your lines: ' + '; '.join('%s ("%s")' % (u['amount'], u['text']) for u in un[:6]) + '. Add each as a line, or leave it out only if it is not a price for this job.' if un else '',
                'The table gives these differently — look at the row and the column heading of each again: ' + '; '.join(
                    '"%s": you gave %s%s' % (u['text'], u['amount'], ', the table ' + ' / '.join(u['other']) if u.get('other') else '') for u in odd[:8]) + '.' if odd else '') if x)
            body['messages'] = [{'role': 'user', 'content': content}, {'role': 'assistant', 'content': text[:20000]}, {'role': 'user', 'content': PROMPT_RECHECK.format(why=why)}]
            try:
                r2, _ = _ask(body, started + TIME_LIMIT * 1.6, r)
                rec2 = reconcile(record_from(r2, True))
                u2, n2, o2 = doubts(rec2)
                rounds = 2
                t2 = _said_total(rec2, own)
                if rec2.get('lines') and (open_ or QT.exact(rec2)) and len(n2) <= len(no) and len(u2) + len(n2) + len(o2) + bool(t2) < len(un) + len(no) + len(odd) + bool(said):
                    rec, raw, un, no, odd, said = rec2, r2, u2, n2, o2, t2
            except Exception:   # noqa: BLE001 — the first reading is kept
                pass
        if text_ or un:
            rec['unread'], rec['unprinted'] = un, no
        if odd:
            rec['unsure'] = odd
    if own:
        rec = _by_own(rec, own, name)
        _missed_extras(rec, own)
    if rec.get('check', {}).get('ok'):
        AC.put('quote', ck, dict(raw, _said={k: rec[k] for k in ('unsure', 'unread', 'unprinted', 'blur', 'headOther') if rec.get(k)}, _put=rec.pop('_put', None), _later=held))
    rec.pop('_put', None)
    look.done()
    out = {'record': rec, 'seconds': round(time.time() - started, 1), 'model': ai_agent.model(), 'rounds': rounds,
           'took': {'prep': round(started - entered, 1), 'ai': list(getattr(_TOOK, 'ai', [])), 'look': getattr(_TOOK, 'look', 0)}}
    # 1D10: nothing proves these fees: the system's own reading goes with them — its pages were read already for the comparison, so the
    # page need not send the file a second time and wait for it
    if held:
        out['later'] = True
    elif seen:
        out['seen'] = True                                                 # every price confirmed: no other reading is needed
    elif rec.get('check', {}).get('theirs') is None or not rec.get('check', {}).get('ok'):
        doc = ((own or {}) if not scan else (look(0) or {})).get('doc')
        if doc:
            try:
                mine = QT.read(blob, name, doc=doc)
                if any(l.get('rate') for l in mine['record'].get('lines') or []):
                    out['text'] = {k: mine[k] for k in ('record', 'sha', 'prose', 'scan')}
            except Exception:  # noqa: BLE001 — the page asks for it
                pass
    return out


def _said_total(rec, own):
    """1D24 · Claude gives no printed total, the file has one that its fees come to: '' when Claude's fees come to it as well, else what to tell it."""
    import quote_text_read as QT
    mine = (own or {}).get('mine') or {}
    if (rec.get('check') or {}).get('theirs') is not None or not QT.exact(mine) or not rec.get('lines'):
        return ''
    r2 = reconcile({**rec, 'quotedTotal': mine['quotedTotal']})
    return '' if r2['check'].get('ok') else 'The quotation does print a total. ' + (r2['check'].get('why') or '')


def _missed_extras(rec, own):
    """1D41 · a fee that is not in their total ("Import customs clearance (optional): RP 40 juta per B/L") and that Claude left out changes no
    sum, so nothing told: the system's own reading of the same file has it, with its price printed there. It is added, and said."""
    try:
        have = {round(abs(float(l['rate'])), 2) for l in rec.get('lines') or [] if l.get('rate')}
        names = ' '.join(str(l.get('type') or '') for l in rec.get('lines') or []).lower()
        for l in (own.get('mine') or {}).get('lines') or []:
            first = re.findall(r'[a-z]{4,}', str(l.get('type') or '').lower())[:2]
            if l.get('rate') and l.get('cond') == 'if' and round(abs(l['rate']), 2) not in have and not l.get('alt') or \
                    l.get('cond') == 'cost' and not l.get('rate') and first and not all(w in names for w in first):
                rec['lines'].append(dict(l))
                rec.setdefault('check', {}).setdefault('fixed', []).append(f"{l['type'][:80]}: added, it stands in the quotation outside their total")
                if l.get('rate') and rec.get('unread'):
                    said = format(l['rate'], ',.2f')
                    rec['unread'] = [u for u in rec['unread'] if said not in str(u.get('amount') or '')]
    except Exception:  # noqa: BLE001 — a help only
        pass


def _by_own(rec, own, name=''):
    """1D24 · what the file's own text settles without a question to Claude: its printed total, a minimum beside a fee, a quotation number or
    a date that Claude read as something that stands nowhere in the file. What it cannot settle is shown to be checked (headOther)."""
    import quote_text_read as QT
    try:
        mine, put = own['mine'], {}
        if (rec.get('check') or {}).get('theirs') is None and QT.exact(mine):
            r2 = reconcile({**rec, 'quotedTotal': mine['quotedTotal']})
            if r2['check'].get('ok'):
                rec, put['quotedTotal'] = r2, mine['quotedTotal']
        said = QT.beside(own, rec)
        if said:
            fresh = reconcile(rec) if (rec.get('check') or {}).get('theirs') is None or not rec['check'].get('ok') else rec
            fresh.setdefault('check', {}).setdefault('fixed', []).extend(said)
            rec, put['min'] = fresh, {l['type']: l['min'] for l in rec['lines'] if l.get('min')}
        fix, odd = QT.head_apart(own, rec, name)
        if fix:
            put['head'] = fix
            rec = _put_right(rec, {'head': fix})
        odd = {k: v for k, v in odd.items() if k not in fix}
        if odd:
            rec['headOther'] = odd
        if put:
            rec['_put'] = put
    except Exception:  # noqa: BLE001 — a check only
        pass
    return rec


def _put_right(rec, put):
    """What _by_own settled, on a reading kept from before as well."""
    put = put if isinstance(put, dict) else {}
    if put.get('quotedTotal'):
        rec = reconcile({**rec, 'quotedTotal': put['quotedTotal']})
    for l in rec.get('lines') or []:
        if (put.get('min') or {}).get(l.get('type')):
            l['min'] = put['min'][l['type']]
    head = put.get('head') or {}
    counted = re.match(r'(\d+) days from', str(rec.get('validityCounted') or ''))
    if 'quoteDate' in head and 'validUntil' not in head and counted and rec.get('validFrom') == rec.get('quoteDate'):
        rec.update(quoteDate=head['quoteDate'], validFrom='', validUntil='')            # "valid for 30 days" was counted from the wrong day
        validity(rec, int(counted.group(1)))
    elif 'quoteDate' in head and rec.get('validFrom') == rec.get('quoteDate'):
        rec['validFrom'] = head['quoteDate']
    rec.update(head)
    return rec


def record_from(r, carried=False):
    """The AI's (or any) reading → the fields of a quote record, bounded; the record is checked again when saved."""
    import quote_changes as QC
    import quote_kinds
    import quote_records as Q

    def num(v):
        try:
            return None if v in (None, '') else round(float(str(v).replace(',', '').replace('RM', '').strip()), 4)
        except ValueError:
            return None

    def day(v):
        v = str(v or '').strip()[:10]
        return v if re.fullmatch(r'\d{4}-\d{2}-\d{2}', v) else ''
    s = lambda v, n=200: re.sub(r'\s+', ' ', str(v or '')).strip()[:n]
    lines, under = [], ''
    for x in (r.get('lines') or [])[:Q.MAX_LINES]:
        if not isinstance(x, dict) or not s(x.get('description')):
            continue
        if carried:                                              # 1D38: a heading is written once, on its first fee
            under = s(x.get('section'), 60) or under
            under = '' if under == '-' else under
            x = {**x, 'section': under}
        rate, cond = num(x.get('rate')), x.get('cond') if x.get('cond') in Q.COND else ''
        if (rate is None or rate == 0) and not cond:
            cond = 'tba'
        cur = s(x.get('currency'), 3).upper() or 'MYR'
        u = Q.unit(x.get('unit'))
        q = num(x.get('qty'))
        line = {'section': s(x.get('section'), 60), 'type': s(x.get('description')), 'rate': rate, 'uom': u,
                'min': num(x.get('min')), 'currency': cur, 'fx': num(x.get('exRate')) if cur != 'MYR' else None,
                # 1C93: a fee with no price (at cost, to be advised, included, "if incurred" with no figure) carries no SST of its own
                'sst': bool(x.get('sst')) and not (rate is None or rate == 0), 'cond': cond, 'alt': bool(x.get('alt')), 'note': s(x.get('note')),
                # 1C87: the quantity priced ("2 x 40HC") on a fee counted in pieces; on a fee per CBM / W/M / kg it is the
                # cargo, checked in reconcile(); the fees a price includes; a percentage of what; a charge from the terms
                'qty': q if q and q > 0 and q != 1 and u in QC.COUNTED else None, '_qty': q if q and q > 0 and u not in QC.COUNTED else None,
                'incl': Q._names(x.get('includes') if x.get('includes') is not None else x.get('incl'), 16, 60),
                'pctOf': (x.get('pctOf') if x.get('pctOf') in Q.PCT_OF else 'freight') if u == '%' else None,
                'from': 'terms' if x.get('fromTerms') in (True, 'true', 1) or x.get('from') == 'terms' else None,
                '_kind': x.get('kind') if x.get('kind') in Q.KINDS else None,
                '_amount': num(x.get('amount')), '_tax': num(x.get('tax'))}
        lines.append({k: v for k, v in line.items() if v not in (None, '', False, []) or k in ('type', 'rate', 'uom')})
    cg = r.get('cargo') if isinstance(r.get('cargo'), dict) else {}
    qt = r.get('quotedTotal') if isinstance(r.get('quotedTotal'), dict) else {}
    out = {'supplier': s(r.get('supplier'), 160), 'quoteRef': s(r.get('quotationNo'), 60), 'quoteDate': day(r.get('date')),
           'validFrom': day(r.get('validFrom')), 'validUntil': day(r.get('validUntil')), 'validityNote': s(r.get('validityNote'), 160),
           'mode': r.get('mode') if r.get('mode') in Q.MODES else '', 'direction': r.get('direction') if r.get('direction') in Q.DIRECTIONS else '',
           'term': s(r.get('term'), 40), 'origin': s(r.get('origin'), 200), 'destination': s(r.get('destination'), 200),
           'pol': s(r.get('pol'), 80), 'pod': s(r.get('pod'), 80), 'project': s(r.get('project'), 60).upper(), 'consignee': s(r.get('consignee'), 160),
           'contact': s(r.get('contact'), 120), 'payment': s(r.get('payment'), 60), 'terms': str(r.get('terms') or '').strip()[:3000],
           'sstPercent': num(r.get('sstPercent')) if 0 <= (num(r.get('sstPercent')) or 0) <= 30 else None,   # 1C93: not a misread amount
           **({'sstNote': s(r.get('sstNote'), 160)} if s(r.get('sstNote'), 160) else {}),
           'cargo': {k: v for k, v in (('pkgs', s(cg.get('pkgs'), 40)), ('kg', num(cg.get('kg'))), ('cbm', num(cg.get('cbm'))), ('text', s(cg.get('text')))) if v not in (None, '')},
           'quotedTotal': {k: num(qt.get(k)) for k in ('before', 'sst', 'total') if num(qt.get(k)) is not None},
           'excludes': Q._names(r.get('excludes'), 20, 80), 'lines': lines}
    if not out['excludes']:
        out.pop('excludes')
    if r.get('lump') in (True, 'true', 1) and any(l.get('rate') for l in lines):
        out['lump'] = True                     # 1D00: one price for the whole job
        main = [l for l in lines if (l.get('rate') or 0) > 0 and not l.get('cond') and not l.get('alt')]
        import quote_prose
        if len(main) == 1 and not quote_prose.LUMP.search(main[0]['type']):
            t = main[0]['type']
            main[0]['type'] = ('Lump sum — ' + (t[:1].lower() + t[1:] if re.match(r'[A-Z][a-z]', t) else t))[:200]
    # 1C99: "Potr" / "Prot" on a supplier's quotation is a slip for "Port" — kept, the route matched nothing already saved
    for k in ('origin', 'destination', 'pol', 'pod'):
        out[k] = re.sub(r"\bF['\u2019\u2018]ort\b", 'Port', out[k])                 # 1D08: a P read as F' on a scan
        out[k] = re.sub(r'\b(P)(?:otr|rot)\b(?=\s+[A-Za-z])', r'\1ort', re.sub(r'\bP(?:OTR|ROT)\b(?=\s+[A-Z])', 'PORT', out[k]))
    # 1C93: from the Peninsula to Sabah / Sarawak / Labuan (or back) is a domestic shipment, whatever the forwarder's form
    # calls it ("Export forwarding charges")
    try:
        import route_side
        if out['direction'] in ('', 'Export') and route_side.direction(out) == 'Domestic':
            out['direction'] = 'Domestic'      # (an import carried on across the sea stays an import)
    except Exception:  # noqa: BLE001 — the direction as read
        pass
    # 1C87: the kind of each fee follows its name (quote_kinds.py); the reader's own kind is kept only for a fee the
    # names do not tell ("Service charge" under the trucking)
    for l in lines:
        k = l.pop('_kind', None)
        if k and k != 'other' and quote_kinds.kind(l, out) == 'other':
            l['kind'] = k
    try:
        import quote_lorry
        quote_lorry.tidy(out)                                       # 1D45: the lorries of a haulier's price list, whoever read it
    except Exception:  # noqa: BLE001 — as it was read
        pass
    validity(out, num(r.get('validityDays')))
    return out


def _end_of_month(d):
    import datetime
    n = (d.replace(day=28) + datetime.timedelta(days=4))
    return n - datetime.timedelta(days=n.day)


def _d(v):
    return '/'.join(reversed(str(v)[:10].split('-')))


def validity(rec, days=None, set_from=True):
    """1C85 · the validity as dates: it starts when stated, else on the quotation date; it ends on the date written, else
    the period written is counted from the start ("90 days", "2 weeks", "1 month", "end of the month"). Nothing written
    stays open (never guessed)."""
    import datetime
    note = str(rec.get('validityNote') or '').lower()
    q = rec.get('quoteDate') or ''
    if not rec.get('validFrom') and q and set_from:
        rec['validFrom'] = q
    # 1D41: "validity End Jan 2026" on a quotation of 14 December 2026: last year's year. It had expired eleven months before it was written
    if q and rec.get('validUntil') and rec['validUntil'] < q and not rec.get('id'):
        v = rec['validUntil']
        try:
            later = datetime.date(int(v[:4]) + 1, int(v[5:7]), min(int(v[8:10]), 28 if v[5:7] == '02' else 31)).isoformat()
        except ValueError:
            later = ''
        gap = (datetime.date.fromisoformat(later) - datetime.date.fromisoformat(q)).days if later else -1
        if 0 <= gap <= 200:
            rec['validUntil'] = later
            rec.setdefault('ask', []).append('The quotation is dated %s and says it is valid until %s. That is read as %s. Ask the supplier if you are not sure.' % (_d(q), _d(v), _d(later)))
    start = rec.get('validFrom') or q
    if rec.get('validUntil') or not start:
        if rec.get('validUntil') and rec.get('validFrom') and rec['validFrom'] > rec['validUntil']:
            rec['validFrom'] = q if q and q <= rec['validUntil'] else ''
        return rec
    d0 = datetime.date.fromisoformat(start)
    if not days:
        m = re.search(r'(\d{1,3})\s*\)?\s*((?:calendar|working)\s+|hari\s+bekerja\s+)?(day|week|month|hari|minggu|bulan)s?\b', note)      # 1D67: "thirty (30) days"
        if m and not re.search(r'(booking|notice|before|eta|storage|free|sebelum|simpanan)', note[max(0, m.start() - 30):m.end() + 20]):
            n = int(m.group(1))
            days = n * 7 if m.group(3) in ('week', 'minggu') else n * 30 if m.group(3) in ('month', 'bulan') else n
            if re.match(r'\W*(?:from|after|dari)\b', note[m.end():]):          # 1D67: "30 days from 1/1/2027": counted from the day it names
                import quote_text_read
                named = quote_text_read.iso_date(note[m.end():m.end() + 40])
                if named and (not q or q <= named <= (datetime.date.fromisoformat(q) + datetime.timedelta(days=120)).isoformat()):
                    start, d0 = named, datetime.date.fromisoformat(named)
    if days and 0 < days <= 730:
        rec['validUntil'] = (d0 + datetime.timedelta(days=int(days))).isoformat()
        rec['validityCounted'] = f'{int(days)} days from {start}'
    elif re.search(r'end\s+of\s+(the\s+|this\s+|that\s+)?month|month[- ]end|hujung\s+bulan|akhir\s+bulan', note):
        rec['validUntil'] = _end_of_month(d0).isoformat()
        rec['validityCounted'] = 'end of the month of ' + start
    elif note:                                                          # 1D68: "valid until 15 Jan": the year is not written
        import quote_text_read
        near = quote_text_read.day_no_year(note, q or start)
        if near:
            rec['validUntil'] = near
    return rec


def _matches(a, b):
    return a is not None and b is not None and abs(a - b) <= max(1.0, abs(b) * 0.005)


def _taxed(lines, qt, p, est):
    """1D24 · the fees that carry SST, found from the SST the supplier printed: "SST 8 % … 42.40" is the tax of 530.00, and of these fees
    only the THC and the customs clearance come to that. The set nearest to the one read; None when two sets fit equally well."""
    want = [l for l in lines if (l.get('rate') or 0) > 0 and not l.get('cond') and not l.get('alt') and str(l.get('uom')).upper() != '%']
    if not p or not (qt.get('sst') or 0) > 0 or not 1 < len(want) <= 16:
        return None
    each = []
    for l in want:
        e = est([dict(l, sst=True)])
        each.append((round(e['sst'] * 100), 1 if l.get('sst') else 0))
    if any(not c for c, _ in each):
        return None
    goal, sums = round(qt['sst'] * 100), {0: [(0, 0)]}                       # sum in sen -> the two sets with the fewest changes
    for i, (c, had) in enumerate(each):
        new = {}
        for s, sets in sums.items():
            for diff, bits in sets:
                for take in (0, 1):
                    if s + take * c > goal + len(each):
                        continue
                    new.setdefault(s + take * c, []).append((diff + (take != had), bits | take << i))
        sums = {s: sorted(v)[:2] for s, v in new.items()}
    found = sorted((d, abs(s - goal), b) for s, v in sums.items() if abs(s - goal) <= (1 if len(each) < 6 else 2) for d, b in v)
    if not found or found[0][0] == 0 or len(found) > 1 and found[1][0] == found[0][0]:
        return None
    return {id(l): bool(found[0][2] >> i & 1) for i, l in enumerate(want)}


def _off_price(l, a, q, cargo, qt):
    """1D41 · "512.4 m3 at RM 610.00 per RT … RM 415,044.00": the supplier multiplied wrong. The price it writes for the quantity it writes is
    what counts here (asked: the system works it out itself, it never takes over a wrong figure). Its amount is only used to see that every
    price of the paper was read: the paper's total is made up of it. → True: l is as on the paper for now, l['_slip'] what it is really."""
    r, u = l.get('rate'), str(l.get('uom') or '').upper()
    if not a or not r or r <= 0 or a <= 0 or u == '%' or l.get('cond') or l.get('alt') or (l.get('currency') or 'MYR') != 'MYR' or l.get('_slip'):
        return False
    sure = bool(q)
    if not q and u in ('CBM', 'W/M'):
        c, k = cargo.get('cbm') or 0, cargo.get('kg') or 0
        q = c if u == 'CBM' else max(c, k / 1000)
        # their amount may be for another quantity (the one charged): that one is a round figure, 680.39934 is none
        if abs(a / r - round(a / r, 2)) < .0006 or q < 20:
            return False
    if not q or abs(r * q - a) <= max(1.0, a * .005) or l.get('min') and (abs(a - l['min']) < .01 or r * q < l['min']):
        return False
    if any(abs(r * q * (1 + t / 100) - a) <= .02 for t in (5, 6, 8, 10)):        # the amount with its SST
        return False
    # the amount is one that their total was made up from
    before = qt.get('before') if qt.get('before') is not None else (qt['total'] - (qt.get('sst') or 0)) if qt.get('total') is not None else None
    if before is None or a > before + 1:
        return False
    weighed = u in ('CBM', 'W/M', 'KG', 'TON')
    clean = abs(round(a / q, 2) * q - a) < .011
    if not clean and not sure or not clean and abs(a / r - round(a / r)) < .005 and not weighed:                     # "2 x 40HC … 7,000": for two
        return False
    if sure and not clean and weighed:
        have = max(cargo.get('cbm') or 0, (cargo.get('kg') or 0) / 1000) if u in ('CBM', 'W/M') else 0
        if abs(q - have) > .011:                                           # the quantity read may be another one's
            return False
    if not weighed and q <= 1:
        return False
    l['_slip'] = {'rate': r, 'uom': u, 'q': q, 'qty': l.get('qty'), 'a': a}
    l['rate'], l['uom'] = a, 'LOT'
    l.pop('qty', None)
    return True


_MONEY = lambda v: 'RM ' + format(v, ',.2f')      # noqa: E731
_PER = {'W/M': 'W/M', 'CBM': 'CBM', 'KG': 'kg', 'TON': 'ton', 'CONT': 'container', 'TRIP': 'trip', 'SET': 'set', 'BL': 'B/L'}


def _worked_out(out):
    """1D41 · the last step: the paper is read (its own figures add up to its own total), now every figure is worked out again from the prices and
    the quantities it writes. Where the supplier multiplied, taxed or added wrong the right figure stands, and out['slips'] says what is wrong:
    [{'type', 'paper', 'right', 'rate', 'qty', 'say'}]."""
    import quote_changes as QC
    c, slips = out.get('check') or {}, []
    for l in out.get('lines') or []:
        x = l.pop('_slip', None)
        if not x:
            continue
        l['rate'], l['uom'], l['amount'] = x['rate'], x['uom'], x['a']
        if x['qty']:
            l['qty'] = x['qty']
        elif x['uom'] not in ('CBM', 'W/M', 'KG', 'TON') and x['q'] != 1:
            l['qty'] = x['q']
        right = round(x['rate'] * x['q'] + 1e-9, 2)
        if abs(right - x['a']) >= .055:
            slips.append({'type': str(l.get('type') or '')[:80], 'paper': x['a'], 'right': right, 'rate': x['rate'], 'qty': x['q'],
                          'say': '%s x %s %s is %s. The quotation writes %s.' % (_MONEY(x['rate']), format(x['q'], ',.10g'), _PER.get(x['uom'], x['uom'].lower()), _MONEY(right), _MONEY(x['a']))})
    qt = out.get('quotedTotal') or {}
    proven = bool(c.get('ok')) and c.get('theirs') is not None and (abs(c.get('diff') or 0) <= .055 or bool(c.get('printed')))
    # "6% on the FOB cost at RM 35 per RT" of a price per RT: worked out from those words, not from the figure beside them
    if out.get('sstShare') and out.get('sstPercent'):
        m = re.search(r'(?:@|\bat\b)\s*(?:RM|MYR)?\s*(\d[\d,]*(?:\.\d+)?)\s*(?:/|per)+\s*(?:/|per)?\s*(rt|revenue\s*ton|w/?m|cbm|m3|mt|tonnes?|tons?|kgs?)\b', str(out.get('sstNote') or ''), re.I)
        on = [l for l in out['lines'] if l.get('sst') and not l.get('cond') and not l.get('alt') and (l.get('rate') or 0) > 0]
        v = float(m.group(1).replace(',', '')) if m else 0
        if m and len(on) == 1 and str(on[0].get('uom')).upper() in ('CBM', 'W/M', 'TON', 'KG') and 0 < v < on[0]['rate']:
            out['sstShare'] = round(v / on[0]['rate'], 9)
        elif slips and (qt.get('sst') or 0) > 0:
            full = QC.estimate({**out, 'sstShare': None}, out.get('cargo') or {})['sst']
            if full > qt['sst']:
                out['sstShare'] = round(qt['sst'] / full, 9)
    if c.get('theirs') is None or not out.get('lines'):
        return out
    e = QC.estimate(out, out.get('cargo') or {})
    if proven and (qt.get('sst') or 0) > 0 and abs(e['sst'] - qt['sst']) >= .055:
        slips.append({'type': 'SST', 'paper': qt['sst'], 'right': e['sst'], 'say': 'SST %s%% comes to %s. The quotation writes %s.' % (format(out.get('sstPercent') or 0, 'g'), _MONEY(e['sst']), _MONEY(qt['sst']))})
    mine = e['total'] if qt.get('total') is not None else e['fees']
    if slips and not proven:                                               # not everything of the paper is explained: it stays a doubt
        c.update({'mine': mine, 'diff': round(mine - c['theirs'], 2)})
        out['slips'] = slips[:8]
        return out
    if proven:
        added = round(c['mine'] - c['theirs'], 2)
        if abs(added) >= .055:
            slips.append({'type': 'Total', 'paper': c['theirs'], 'right': c['mine'], 'say': 'Their own figures add up to %s. The quotation writes %s.' % (_MONEY(c['mine']), _MONEY(c['theirs']))})
        if slips:
            c.update({'mine': mine, 'diff': round(mine - c['theirs'], 2), 'printed': True})
            out['slips'] = slips[:8]
    return out


def reconcile(rec, own=False):
    """What was read, checked against the paper (_reconciled) and then worked out again (_worked_out): the prices and quantities are the
    supplier's, the sums are ours."""
    import copy
    rec = copy.deepcopy(rec)
    # a reading that went through here before: the wrong figures of the paper are needed to check it once more
    for x in [x for x in rec.pop('slips', None) or [] if isinstance(x, dict)]:
        l = next((l for l in rec.get('lines') or [] if x.get('rate') and str(l.get('type') or '')[:80] == x.get('type') and l.get('rate') == x['rate']), None)
        if l is not None and not l.get('_amount'):
            l['_amount'], l['_qty'] = x.get('paper'), x.get('qty')
        rec.pop('sstShare', None)
    return _worked_out(_reconciled(rec, own))


def _reconciled(rec, own=False):
    """1C85 · what was read, checked against the supplier's own printed total. A printed line amount and tax correct a
    unit ("1 TON" was the lorry, per trip), an SST flag, and the quantity the supplier priced (their total for 3 W/M);
    then the usual misreadings are tried — a minimum of one unit not read, SST read where none is charged, a charge
    marked "if incurred" that the total does include — and the first that adds up to their total is kept.
    rec['check'] = {ok, mine, theirs, diff, why, fixed: [what was corrected]}."""
    import copy
    import quote_changes as QC
    given = rec
    rec = copy.deepcopy(rec)
    lines = rec.get('lines') or []
    cargo = dict(rec.get('cargo') or {})
    for l in lines:
        if _off_price(l, l.get('_amount'), l.get('_qty') or l.get('qty'), cargo, rec.get('quotedTotal') or {}):
            l.pop('_qty', None)
    # 1D24: how much the other fees per CBM are priced for (their amount over their price, both in ringgit): a freight in dollars is for as much
    told = {round(l['_amount'] / l['rate'], 2) for l in lines if str(l.get('uom') or '').upper() in ('CBM', 'W/M') and (l.get('currency') or 'MYR') == 'MYR' and l.get('_amount') and (l.get('rate') or 0) > 0
            and not (l.get('min') and abs(l['_amount'] - l['min']) < 0.01)}
    either = False
    qt = rec.get('quotedTotal') or {}
    fixed = []
    TRANSPORT = re.compile(r'transport|haulage|lorry|truck|trucking|delivery', re.I)
    used, used_kg, pcts, own_q_, told_by = [], [], [], [], []
    for l in lines:
        a, t, q_read = l.pop('_amount', None), l.pop('_tax', None), l.pop('_qty', None)
        if not l.get('cond') and not l.get('alt'):
            l['_paper'] = a
        if t is not None and a:
            if t > 0 and not l.get('sst'):
                l['sst'] = True
                fixed.append(f"{l['type']}: SST (a tax is printed on it)")
            elif t == 0 and l.get('sst'):
                l['sst'] = False
        r, fx = l.get('rate'), (l.get('fx') if (l.get('currency') or 'MYR') != 'MYR' else 1)
        u = str(l.get('uom') or '').upper()
        if q_read and u in ('CBM', 'W/M', 'KG', 'TON') and not l.get('cond') and not l.get('alt'):
            own_q_.append((l, q_read))
        if u == '%':
            if a and r and not l.get('cond') and not l.get('alt'):
                pcts.append((l, a))
            continue
        if a and r and r > 0 and fx:
            q = a / (r * fx)
            if fx != 1:
                # 1C87: an amount printed in the line's own currency (USD 360 for 2 x USD 180) or already in ringgit
                own_q, have = a / r, QC._qty(l, {'cbm': cargo.get('cbm'), 'kg': cargo.get('kg')})
                if u in ('CBM', 'W/M') and have in (None, 1) and len(told) == 1:
                    have = next(iter(told))
                near = (lambda v: abs(v - have)) if u in ('CBM', 'W/M', 'KG', 'TON') and have not in (None, 1) else (lambda v: abs(v - round(v)) + (1 if v < 0.999 else 0))
                either = either or u in ('CBM', 'W/M', 'KG') and have in (None, 1)
                if (near(own_q) < near(q)) != (own and have in (None, 1)):
                    q = own_q
            if u in ('TON', 'KG', 'CBM', 'W/M') and abs(q - 1) < 0.005 and abs(QC._qty(l, {'cbm': cargo.get('cbm'), 'kg': cargo.get('kg')}) - 1) > 0.02 \
                    and TRANSPORT.search(l.get('type') or ''):
                l['uom'] = 'TRIP'
                fixed.append(f"{l['type']}: per trip (the printed amount is one trip)")
            elif u in ('CBM', 'W/M') and not (l.get('min') and abs(a - l['min'] * fx) < 0.01):
                used.append(round(q, 3))
                told_by.append((l, a, r, fx, q))
            elif u == 'KG' and not (l.get('min') and abs(a - l['min'] * fx) < 0.01):
                used_kg.append(round(q, 1))
                told_by.append((l, a, r, fx, q))
            elif u in QC.COUNTED and q > 1.5 and abs(q - round(q)) < 0.01 and not l.get('qty') and not l.get('cond') and not l.get('alt'):
                # 1C87: "2 x 40HC … 7,000.00" — the printed amount is for two
                l['qty'] = round(q)
                fixed.append(f"{l['type']}: × {round(q)} (the printed amount)")
        elif q_read and u in ('CBM', 'W/M') and not l.get('cond') and not l.get('alt'):
            used.append(round(q_read, 3))
        elif q_read and u == 'KG' and not l.get('cond') and not l.get('alt'):
            used_kg.append(round(q_read, 1))
    # 1D41: one fee alone whose amount is for a quantity that is neither the cargo printed nor a round figure (25.43 CBM at RM 38 … RM 969.99):
    # multiplied wrong, no other cargo
    if len(told_by) == 1 and told_by[0][3] == 1:
        l, a, r, _, q = told_by[0]
        kg = str(l.get('uom')).upper() == 'KG'
        have = (cargo.get('kg') or 0) if kg else (cargo.get('cbm') or 0) if str(l.get('uom')).upper() == 'CBM' else max(cargo.get('cbm') or 0, (cargo.get('kg') or 0) / 1000)
        if have > 0 and abs(have * r - a) >= .055 and abs(q - have) > (.51 if kg else .0051) and all(abs(round(q, n) * r - a) >= .011 for n in ((0, 1) if kg else (0, 1, 2))) and not l.get('cond') and not l.get('alt'):
            l['_slip'] = {'rate': r, 'uom': str(l.get('uom')).upper(), 'q': have, 'qty': l.get('qty'), 'a': a}
            l['rate'], l['uom'] = a, 'LOT'
            l.pop('qty', None)
            (used_kg if kg else used).clear()
            own_q_ = [x for x in own_q_ if x[0] is not l]
    # the quantity the supplier priced the cargo at, when every per-CBM / W/M line says the same
    if used and max(used) - min(used) < 0.01:
        q = used[0]
        have = max(cargo.get('cbm') or 0, (cargo.get('kg') or 0) / 1000)
        if q > 0 and abs(q - have) > 0.01:
            cargo['cbm'] = q
            if (cargo.get('kg') or 0) / 1000 > q:
                cargo.pop('kg', None)
            fixed.append(f'their total is for {q:g} W/M')
            rec['cargo'] = cargo
    # 1C87: per kg — the weight they charged (an air quotation's chargeable weight)
    if used_kg and max(used_kg) - min(used_kg) < 0.05:
        q = used_kg[0]
        if q > 0 and abs(q - (cargo.get('kg') or 0)) > 0.05:
            cargo['kg'] = q
            fixed.append(f'their total is for {q:g} kg (the weight charged)')
            rec['cargo'] = cargo
    # 1D25: a quantity printed on a fee per CBM or kg that is not the cargo's ("CFS 2.00 W/M x 38.00" of a cargo of 1.4) stays on that fee
    for l, q in own_q_:
        if str(l.get('uom') or '').upper() in ('CBM', 'W/M', 'KG', 'TON'):
            have = QC._qty(l, {'cbm': cargo.get('cbm'), 'kg': cargo.get('kg')})
            if abs(q - have) > max(0.011, 0.004 * have):
                l['qty'] = round(q, 3)
    # 1C87: a percentage with its amount printed — of the freight or of all the fees, whichever the amount is; an
    # "amount" that is the figure itself was a price, not a percentage
    if pcts:
        for l, a in pcts:
            b = QC.bases({'lines': lines, 'sstPercent': rec.get('sstPercent')}, rec.get('cargo') or cargo)
            r = l.get('rate') or 0
            hit = next((o for o in (l.get('pctOf') or 'freight', 'freight', 'all') if b.get(o) and abs(r / 100 * b[o] - a) <= max(0.5, a * 0.005)), None)
            if hit and hit != l.get('pctOf'):
                l['pctOf'] = hit
                fixed.append(f"{l['type']}: {r:g}% of {'the freight' if hit == 'freight' else 'all the fees'}")
            elif not hit and abs(a - r) < 0.005:
                l['uom'] = 'LOT'
                l.pop('pctOf', None)
                fixed.append(f"{l['type']}: an amount, not a percentage")
    # 1C87: their SST printed but not its rate — the rate their SST is of the fees marked (6, 8 or 10 %)
    if not rec.get('sstPercent') and (qt.get('sst') or 0) > 0:
        base = QC.estimate({**rec, 'lines': lines, 'sstPercent': 100}, rec.get('cargo') or {})['sst']
        if base > 0:
            p = qt['sst'] / base * 100
            hit = next((x for x in (8, 6, 10, 5) if abs(p - x) < 0.05), None)
            if hit:
                rec['sstPercent'] = float(hit)
                fixed.append(f'SST {hit}% (their SST on the fees marked)')
    # 1D03: neither their SST nor its rate was read, but fees are marked with it: the rate the printed total has over the fees
    elif not rec.get('sstPercent') and (qt.get('total') or 0) > 0 and any(l.get('sst') for l in lines):
        e = QC.estimate({**rec, 'lines': lines, 'sstPercent': 100}, rec.get('cargo') or {})
        p = (qt['total'] - e['fees']) / e['sst'] * 100 if e['sst'] > 0 else 0
        hit = next((x for x in (8, 6, 10) if abs(p - x) < 0.03), None)
        if hit:
            rec['sstPercent'] = float(hit)
            fixed.append(f'SST {hit}% (their total over the fees marked)')
    theirs = qt.get('total') if qt.get('total') is not None else qt.get('before')
    with_tax = qt.get('total') is not None

    def v_taxed(r):
        got = _taxed(r['lines'], qt, rec.get('sstPercent'), lambda ls: QC.estimate({**r, 'lines': ls}, r.get('cargo') or {}))
        for l in r['lines']:
            if got and id(l) in got:
                l['sst'] = got[id(l)]
        return 'SST on the fees their SST amount is of'

    def v_sstpart(r):
        # 1D41: "SST 6 % on the FOB cost at RM 35 per RT … 1,076.04" of a price of 415,044.00: their SST is of a part of the price
        ls = [l for l in r['lines'] if not l.get('cond') and not l.get('alt') and (l.get('rate') or 0) > 0]
        if not any(l.get('sst') for l in ls):
            for l in ls:
                l['sst'] = True
        full = QC.estimate({**r, 'sstShare': None}, r.get('cargo') or {})
        near_ = abs(full['fees'] + qt['sst'] - theirs) <= 1.0 if with_tax else abs(full['fees'] - theirs) <= 1.0
        if near_ and 0 < qt['sst'] < full['sst'] - 1:
            r['sstShare'] = round(qt['sst'] / full['sst'], 9)
        return 'their SST is only on a part of the price: RM %s, as printed' % format(qt['sst'], ',.2f')

    def total(r):
        e = QC.estimate(r, r.get('cargo') or {})
        return e['total'] if with_tax else e['fees']

    def v_min(r):
        c = r.get('cargo') or {}
        for l in r['lines']:
            if not l.get('min') and str(l.get('uom')).upper() in ('CBM', 'W/M', 'TON', 'KG') and (l.get('rate') or 0) > 0 \
                    and QC._qty(l, {'cbm': c.get('cbm'), 'kg': c.get('kg')}) < 1:
                l['min'] = l['rate'] * (l.get('fx') or 1 if (l.get('currency') or 'MYR') != 'MYR' else 1)
        return 'a minimum of one unit'

    def v_nosst(r):
        for l in r['lines']:
            l['sst'] = False
        return 'no SST on these fees'

    def v_counted(r):
        for l in r['lines']:
            if l.get('cond') == 'if' and (l.get('rate') or 0) > 0:
                l['cond'] = ''
        return 'the charges marked "if" are in their total'
    def v_pctall(r):
        for l in r['lines']:
            if str(l.get('uom')).upper() == '%' and l.get('pctOf') != 'value':
                l['pctOf'] = 'all'
        return 'the percentages are of all the fees'
    def v_one(r):
        for l in r['lines']:
            if str(l.get('uom')).upper() in ('CONT', 'TRIP') and (l.get('qty') or 0) > 1:
                l.pop('qty', None)
        return 'one container / trip on each fee'

    def v_sstall(r):
        for l in r['lines']:
            if not l.get('cond') and not l.get('alt') and str(l.get('uom')).upper() != '%':
                l['sst'] = True
        return 'SST on every fee'

    def v_sstoff(r):
        # 1D69: the discount is taken off after the tax: SST on every fee, none on the discount
        for l in r['lines']:
            if not l.get('cond') and not l.get('alt') and str(l.get('uom')).upper() != '%':
                l['sst'] = (l.get('rate') or 0) > 0
        return 'SST on every fee, taken before the discount'

    def v_sstlocal(r):
        for l in r['lines']:
            if not l.get('cond') and not l.get('alt') and str(l.get('uom')).upper() != '%':
                l['sst'] = not re.search(r'\bfreight\b', str(l.get('type') or ''), re.I)
        return 'SST on every fee but the freight'
    tries = [(), (v_min,), (v_nosst,), (v_min, v_nosst), (v_counted,), (v_min, v_counted), (v_nosst, v_counted), (v_min, v_nosst, v_counted)]
    if any(str(l.get('uom')).upper() == '%' and l.get('pctOf') == 'freight' for l in lines):
        tries += [(v_pctall,), (v_min, v_pctall), (v_nosst, v_pctall)]
    if any(str(l.get('uom')).upper() in ('CONT', 'TRIP') and (l.get('qty') or 0) > 1 for l in lines):
        tries += [(v_one,), (v_one, v_nosst)]
    if rec.get('sstPercent') and (qt.get('sst') or 0) > 0:
        tries += [(v_taxed,), (v_min, v_taxed)]
    if rec.get('sstPercent') and (qt.get('sst') or 0) > 0 and theirs is not None:
        tries += [(v_sstpart,), (v_min, v_sstpart)]
    # 1C87: "Above rates subject to SST 6%" — the tax on the freight too (a local shipment), or on every local charge and
    # surcharge but the freight itself, when their total says so
    if rec.get('sstPercent') and any(not l.get('sst') and not l.get('cond') and not l.get('alt') for l in lines):
        if any(re.search(r'\bfreight\b', str(l.get('type') or ''), re.I) and not l.get('cond') and not l.get('alt') for l in lines):
            tries += [(v_sstlocal,), (v_min, v_sstlocal)]
        tries += [(v_sstall,), (v_min, v_sstall)]
        if any(str(l.get('uom')).upper() in ('CONT', 'TRIP') and (l.get('qty') or 0) > 1 for l in lines):
            tries += [(v_one, v_sstlocal), (v_one, v_sstall)]
    if rec.get('sstPercent') and any((l.get('rate') or 0) < 0 and not l.get('cond') for l in lines) and with_tax:
        tries += [(v_sstoff,), (v_min, v_sstoff)]
    # 1C87: a charge written only in the terms that every shipment pays is counted here — their printed total may leave it out
    in_terms = lambda l: l.get('from') == 'terms' and not l.get('cond') and not l.get('alt')
    has_terms = any(in_terms(l) for l in lines)
    best, near = None, None
    if theirs is not None and lines:
        for t in tries:
            r = copy.deepcopy(rec)
            r['lines'] = copy.deepcopy(lines)
            what = [f(r) for f in t]
            if t == (v_nosst,) and (qt.get('sst') or 0) > 0:
                continue
            mine = total(r)
            ways = [(mine, [])]
            if has_terms:
                ways.append((total(dict(r, lines=[l for l in r['lines'] if not in_terms(l)])), ['their total leaves out the charges written only in their terms']))
            for m2, why2 in ways:
                if _matches(m2, theirs):
                    # 1C87: to the cent before "near enough" (RM 4.62 apart is an SST flag read wrong, not rounding)
                    if abs(m2 - theirs) <= 0.05 or r.get('sstShare') and abs(m2 - theirs) <= 1.0:      # 1D41: their SST as printed
                        best = (r, what + why2, mine)
                        break
                    near = near or (r, what + why2, mine)
            if best is not None and best[0] is not None:
                break
            if best is None:
                best = (None, None, mine)
        if (best is None or best[0] is None) and near:
            best = near
    if best and best[0] is not None:
        out, what, mine = best
        tw = 'their total leaves out the charges written only in their terms'
        out['check'] = {'ok': True, 'mine': mine, 'theirs': theirs, 'diff': round(mine - theirs, 2), 'fixed': fixed + [w for w in what if w != tw]}
        # 1D41: every fee is the amount printed beside it and the SST is the one printed: the supplier's own addition is out by a few sen
        if theirs is not None and .055 < abs(mine - theirs) <= 1.0 and qt.get('sst') and with_tax:
            e = QC.estimate(out, out.get('cargo') or {})
            on = [l for l in out['lines'] if not l.get('cond') and not l.get('alt') and l.get('rate')]
            if abs(e['sst'] - qt['sst']) < .006 and on and all(l.get('_paper') for l in on) and abs(sum(l['_paper'] for l in on) - e['fees']) < .006:
                out['check']['printed'] = True
        for l in out['lines']:
            l.pop('_paper', None)
        if tw in what:
            out['check']['terms'] = round(mine - theirs, 2)      # what the charges from the terms add to their total
        return out
    if either and not own and theirs is not None:                          # 1D24: the amounts beside a price in dollars may be in ringgit, or in dollars
        other = _reconciled(given, True)
        if (other.get('check') or {}).get('ok'):
            return other
    papers = [(l, l.pop('_paper', None)) for l in lines]
    rec['lines'] = lines
    mine = total(rec) if lines else 0
    why = ''
    if theirs is not None:
        e = QC.estimate(rec, rec.get('cargo') or {})
        why = (f"The fees you read come to RM {e['fees']:,.2f} before tax and RM {e['total']:,.2f} with SST, but the printed "
               f"{'total' if with_tax else 'total before tax'} you read is RM {theirs:,.2f}.")
    else:
        why = 'No printed total was read — find the final total of the quotation.'
    rec['check'] = {'ok': theirs is None and bool(lines), 'mine': mine, 'theirs': theirs,
                    'diff': round(mine - theirs, 2) if theirs is not None else None, 'why': why, 'fixed': fixed}
    # 1D41: every fee is the amount printed beside it and still they do not add up: the supplier's addition, or a fee that was not read
    on = [(l, a) for l, a in papers if not l.get('cond') and not l.get('alt') and l.get('rate')]
    if theirs is not None and len(on) > 1 and all(a for _, a in on) and abs(sum(a for _, a in on) - QC.estimate(rec, rec.get('cargo') or {})['fees']) < .055:
        rec['check']['added'] = True
    return rec
