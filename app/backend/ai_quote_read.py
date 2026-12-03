"""1C33 · Claude reads a supplier quotation when the normal reading does not add up to the printed total.

Used by the Quotation workbench ("Map supplier quote") and by Ask AI ("create a quotation from these files"). The
file itself goes to Claude: a PDF as a document, a picture as an image, an Outlook e-mail as its text plus its
attached PDFs / pictures, an Excel sheet as its cell text. Claude answers with the fee lines as JSON. The browser
uses that reading only on proof (its lines add up to a total that is printed in the file) — see quotation_workbench.js.

Only with a Claude key (ANTHROPIC_API_KEY). Nothing is stored. BM_AI_QUOTE_READ=0 turns it off.
"""
import base64
import json
import os
import re
import time

TIME_LIMIT = 50          # seconds — the user is waiting in the dialog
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
    """Pictures over ~1.5 MB or larger than 2000 px are made smaller (faster, cheaper, same reading)."""
    try:
        from PIL import Image
        import io
        img = Image.open(io.BytesIO(blob))
        if max(img.size) <= 2000 and len(blob) <= 1_500_000:
            return blob, _image_type(blob)
        img.thumbnail((2000, 2000))
        out = io.BytesIO()
        img.convert('RGB').save(out, format='JPEG', quality=85)
        return out.getvalue(), 'image/jpeg'
    except Exception:
        return blob, _image_type(blob)


def _blocks_for(blob, name):
    low = (name or '').lower()
    if blob.startswith(b'%PDF'):
        return [{'type': 'document', 'source': {'type': 'base64', 'media_type': 'application/pdf',
                                                'data': base64.b64encode(blob).decode()}}]
    if _image_type(blob):
        small, kind = _small_image(blob)
        return [{'type': 'image', 'source': {'type': 'base64', 'media_type': kind, 'data': base64.b64encode(small).decode()}}]
    if low.endswith('.msg') or blob[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' and not low.endswith('.xls'):
        import ole_files
        msg = ole_files.read_msg(blob)
        out = [{'type': 'text', 'text': 'E-mail from %s <%s>\nSubject: %s\n\n%s' % (
            msg.get('from', ''), msg.get('fromEmail', ''), msg.get('subject', ''), (msg.get('body') or '')[:30000])}]
        for att in (msg.get('attachments') or [])[:6]:
            data = att.get('data') or b''
            if len(data) < 2000 and _image_type(data):
                continue                                 # signature icons
            if data.startswith(b'%PDF') or _image_type(data):
                out.append({'type': 'text', 'text': 'Attachment: ' + str(att.get('name') or '')[:120]})
                out.extend(_blocks_for(data, att.get('name') or ''))
        return out
    # Excel / CSV: the cell text, row by row
    import supplier_document_import as sdi
    doc = sdi.extract(blob, name, store=False, with_pages=True)
    rows = []
    for p in doc.get('pages') or []:
        rows.append('--- ' + str(p.get('sheet') or 'page %s' % p.get('page')))
        for line in p.get('lines') or []:
            rows.append(' | '.join(c.get('t', '') for c in line.get('cells') or []))
    return [{'type': 'text', 'text': '\n'.join(rows)[:60000]}]


def read(blob, name=''):
    """{'reading': {...}} — Claude's reading of the quotation, or raises ValueError."""
    if not enabled():
        raise ValueError('The AI reading needs Claude (ANTHROPIC_API_KEY)')
    if not blob or len(blob) > MAX_FILE:
        raise ValueError('File must be under 12 MB for the AI reading')
    import ai_agent
    content = _blocks_for(blob, name) + [{'type': 'text', 'text': PROMPT}]
    body = {'model': ai_agent.model(), 'max_tokens': 8000, 'output_config': {'effort': 'low'},
            'messages': [{'role': 'user', 'content': content}]}
    started = time.time()
    res = ai_agent._send(body, started + TIME_LIMIT)
    text = ''.join(b.get('text') or '' for b in res.get('content') or [] if b.get('type') == 'text')
    m = re.search(r'\{.*\}', text, re.S)
    if not m:
        raise ValueError('The AI could not read fee lines from this file')
    try:
        reading = json.loads(m.group(0))
    except ValueError:
        raise ValueError('The AI answer could not be read')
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
    out['model'] = ai_agent.model()
    return {'reading': out}
