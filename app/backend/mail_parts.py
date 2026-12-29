"""1D43 · which part of an e-mail is the quotation, and which of its files and pictures belong to it.

An e-mail of a supplier carries the whole talk under it: the first quotation with its own pictures, our enquiry with our photos, and in
every message the logo and the banner of a signature. All of them were read, sent to the AI and paid for, and a picture of the old
price could stand beside the new one.

    view(msg) -> {'text': the message with the quotation, its pictures marked in their places (mail_html.PIC),
                  'older': the messages under it (for the route), 'files': [the files and pictures that belong to it, in reading order],
                  'left': [names left out], 'told': has the message prices of its own, 'newer': the messages over it, 'at': which message it is,
                  'same': it changes a price and says the rest remains}"""
import hashlib
import re

import mail_html

_SIGN = re.compile(r'^\W*(?:(?:thanks?|thank\s+you|many\s+thanks|with|best|kind|warm|yours?)\b[\w\s,&]{0,30}\b(?:regards?|sincerely|faithfully|truly)|(?:best\s+|kind\s+|warm\s+)?regards|sekian|yang\s+benar|salam\s+hormat|b\.?\s*rgds|rgds)\b', re.I)


def _size(data):
    try:
        import io
        from PIL import Image
        return Image.open(io.BytesIO(data)).size
    except Exception:  # noqa: BLE001
        return 0, 0


def _is_picture(att):
    import supplier_document_import as sdi
    return sdi._is_image(att.get('data') or b'', str(att.get('name') or '').lower())


def view(msg):
    import quote_text_read as QT
    import supplier_document_import as sdi
    marked = str(msg.get('marked') or msg.get('body') or '')
    lines = marked.split('\n')
    parts = QT._thread(lines)
    where = {}                                       # content id -> (message, line)
    for k, (a, b, _s) in enumerate(parts):
        for i in range(a, b):
            for cid in mail_html.PIC_RX.findall(lines[i]):
                where.setdefault(cid.lower(), (k, i))
    atts, seen = [], set()
    for a in msg.get('attachments') or []:
        data = a.get('data') or b''
        key = hashlib.sha256(data).digest()
        if key in seen:
            continue
        seen.add(key)
        atts.append((a, where.get(str(a.get('cid') or '').lower()) if a.get('cid') else None, _is_picture(a)))
    offers = next((k for k, x in enumerate(parts) if QT._offers([mail_html.PIC_RX.sub(' ', y) for y in lines[x[0]:x[1]]])), None)
    big = lambda a: sdi._worth_reading(a, True)      # noqa: E731 — as large as a document or a table
    files = [a for a, _at, pic in atts if not pic]
    shown = sorted(at[0] for a, at, pic in atts if pic and at and big(a))
    if offers is not None:
        # an answer that says "see the new rate" with a picture stands over the old prices written under it
        used = min([offers] + [k for k in shown if k < offers and any(at and at[0] == k and pic and big(a) and not _signed(lines, parts[k], at[1]) for a, at, pic in atts)])
    else:
        used = shown[0] if shown and not files else 0
    same = bool(QT._REST_SAME.search(mail_html.clean('\n'.join(lines[parts[used][0]:parts[used][1]]))))      # "haulage RM 900, the rest remains": the one under it counts as well
    a0, b0, subject = parts[used]
    told = QT._offers([mail_html.PIC_RX.sub(' ', y) for y in lines[a0:b0]])
    keep, left = [], []
    before = any(pic and at and at[0] == used and big(a) and not _signed(lines, parts[used], at[1]) for a, at, pic in atts)
    for a, at, pic in atts:
        ok = True
        if pic:
            ok = sdi._worth_reading(a, told or before)
            if ok and at:
                ok = (at[0] == used or same and at[0] > used) and not ((told or before) and _signed(lines, parts[at[0]], at[1]))
        (keep if ok else left).append((at[1] if at else 10 ** 9, a))
    if not keep and not told and not files:            # nothing told and nothing left: rather one picture too many
        keep, left = [x for x in left if sdi._worth_reading(x[1], False)], [x for x in left if not sdi._worth_reading(x[1], False)]
    keep.sort(key=lambda x: x[0])
    own = {str(a.get('cid') or '').lower() for _l, a in keep if a.get('cid')}
    text = [re.sub(r'^\s*(?:>\s?)+', '', x) for x in lines[a0:b0]]
    text = '\n'.join(([subject] if subject else []) + [mail_html.PIC_RX.sub(lambda m: m.group(0) if m.group(1).lower() in own else ' ', x) for x in text])
    newer = '\n'.join('\n'.join(lines[x[0]:x[1]]) for x in parts[:used])
    older = '\n'.join('\n'.join(lines[x[0]:x[1]]) for x in parts[used + 1:])
    return {'text': re.sub(r'\n\s*\n+', '\n', text).strip('\n'), 'older': mail_html.clean(older).strip(), 'files': [a for _l, a in keep], 'left': [str(a.get('name') or '') for _l, a in left], 'told': told,
            'newer': mail_html.clean(newer).strip(), 'same': same, 'at': used}


def _signed(lines, part, at):
    """Does the picture on line `at` stand under the greeting that ends the message (a logo, a banner)?"""
    return any(_SIGN.match(mail_html.PIC_RX.sub(' ', x).strip()) for x in lines[part[0]:at])


def told(msg):
    """What of the e-mail was read, for the page: {'from': ['the message', 'Quote.pdf'], 'shut': [{'name', 'why'}]} — shut: a file that holds
    something nobody can open here, in words the user can act on (it was passed over in silence)."""
    import ai_quote_read
    import supplier_document_import as sdi
    see = view(msg)
    names, shut = ['the message'] if see['told'] else [], []
    for a in see['files']:
        data, name = a.get('data') or b'', str(a.get('name') or 'attachment')[:120]
        low, why = name.lower(), ''
        if low == 'winmail.dat':
            why = 'Outlook packed the files of this e-mail into it. Ask the supplier to send the quotation again as a PDF.'
        elif re.search(r'\.(?:doc|rtf|odt|pages|ppt|pptx|rar|7z|heic)$', low):
            why = 'This kind of file cannot be read here. Save it as a PDF and scan that.'
        elif low.endswith('.zip'):
            why = 'It has a password, or no quotation in it. Open it and scan the file inside.'
        elif data.startswith(b'%PDF') or low.endswith(('.pdf', '.xlsx', '.xlsm', '.xls')):
            why = sdi.refuse(data, name)
        elif not (low.endswith(('.docx', '.csv')) or _is_picture(a)):
            continue
        if why:
            shut.append({'name': name, 'why': why})
        elif _is_picture(a):
            names.append('the picture in it' if a.get('cid') else name)
        elif not (see['told'] and ai_quote_read._no_offer(data, msg.get('body') or '')):      # (our own packing list sent back has no price)
            names.append(name)
    return {'from': list(dict.fromkeys(names))[:8], 'shut': shut[:5]}


def several(msg):
    """Two quotations or more in one e-mail, each a file with its own quotation number and its own prices: [{'name', 'ref'}] in the order of
    their files, else []. They were read into one record, one supplier's fees under the other's number. Only files with their own text are looked at."""
    import quote_text_read as QT
    import supplier_document_import as sdi
    files = [a for a in view(msg)['files'] if not _is_picture(a)]
    if len(files) < 2:
        return []
    out = []
    for a in files[:8]:
        data, name = a.get('data') or b'', str(a.get('name') or 'attachment')
        try:
            with QT._turn():
                if data.startswith(b'%PDF'):
                    import pymupdf as fitz
                    with fitz.open(stream=data, filetype='pdf') as pdf:
                        if pdf.needs_pass or any(len(p.get_text('text').strip()) < 50 for p in list(pdf)[:4]):
                            continue                                   # a scan: not read twice only to know its number
                doc = sdi._pages_for(data, name, False)
                got = QT._reading({'body': '', 'pages': doc.get('pages') or [], 'source': {'name': name}}) if doc else {}
        except Exception:  # noqa: BLE001 — it is told of when the e-mail is read
            continue
        ref = re.sub(r'\W', '', str(got.get('quotationNo') or '')).upper()
        if ref and any(l.get('rate') for l in got.get('lines') or []):
            out.append({'name': name[:120], 'ref': str(got['quotationNo'])[:60], '_ref': ref, '_att': a})
    return out if len({x['_ref'] for x in out}) > 1 else []


def part(msg, k):
    """(bytes, name) of the k-th of several()."""
    got = several(msg)
    if not 0 <= k < len(got):
        raise ValueError('That quotation is not in the e-mail')
    return got[k]['_att']['data'], got[k]['name']
