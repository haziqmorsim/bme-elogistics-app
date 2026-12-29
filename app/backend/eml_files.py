"""BoilerMech 1D06 · e-mails as files: .eml (the new Outlook, Gmail "Download message", Apple Mail, Thunderbird) read into the same
words as an Outlook .msg (ole_files.read_msg), and one door for both.

    is_mail(blob, name)  -> 'msg' / 'eml' / ''
    read(blob, name)     -> {'subject','from','fromEmail','to','sent','body','plainBody','htmlText','attachments':[{'name','data','size'}]}
Nothing is stored."""
import datetime
import email
import email.policy
import email.utils
import io
import re
import threading
import zipfile

OLE = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'
_HEAD = re.compile(rb'(?im)^(?:received|return-path|delivered-to|mime-version|message-id|from|date|subject|to|x-[a-z0-9-]+|arc-[a-z-]+|dkim-signature|authentication-results|content-type|thread-topic)\s*:')
MAX_ATTACHMENTS = 20


def is_mail(blob, name=''):
    low = str(name or '').lower()
    if low.endswith('.msg') or blob[:8] == OLE and not low.endswith(('.xls', '.doc', '.ppt')):
        return 'msg'
    if low.endswith('.eml'):
        return 'eml'
    if not low.endswith(('.txt', '.csv', '.htm', '.html')) and blob[:1].isalpha() and len(_HEAD.findall(blob[:6000])) >= 4 and re.search(rb'(?im)^(?:mime-version|message-id|received)\s*:', blob[:20000]):
        return 'eml'
    return ''


def _text(part):
    try:
        return str(part.get_content())
    except Exception:  # noqa: BLE001 — an unknown or wrong character set
        raw = part.get_payload(decode=True) or b''
        for enc in (part.get_content_charset() or 'utf-8', 'utf-8', 'cp1252', 'latin-1'):
            try:
                return raw.decode(enc)
            except (LookupError, UnicodeDecodeError):
                continue
        return raw.decode('latin-1', 'replace')


def whole(msg, plain, marked, inner=()):
    """1D43 · one message put together: the words a person reads, the messages attached to it under them, and the files inside a .zip or
    an e-mail attached as a file. 'body': the words; 'marked': the same with the place of each picture (mail_html.PIC)."""
    import mail_html
    plain = str(plain or '').replace('\r\n', '\n').replace('\r', '\n').replace('\xa0', ' ')
    html_text = mail_html.clean(marked)
    # the text part puts every table cell on a line of its own and shows what is crossed out: the page itself is read when it has the words
    count = lambda t: len(re.findall(r'\w+', t))      # noqa: E731
    use = marked if html_text.strip() and (not plain.strip() or re.search(r'(?m)^[^\n]*\S\t+[^\n]*\S', html_text) or count(html_text) >= .6 * count(plain)) else plain
    msg = {**msg, 'attachments': list(msg.get('attachments') or [])}
    inner, atts = list(inner), []
    for a in msg['attachments']:
        more = _opened(a)
        if more is None:
            atts.append(a)
        elif isinstance(more, dict):
            inner.append(more)
        else:
            atts += more
    for m in inner:
        use += '\n\nFrom: %s <%s>\nSent: %s\nSubject: %s\n\n%s' % (m.get('from') or '', m.get('fromEmail') or '', m.get('sent') or '', m.get('subject') or '', m.get('marked') or m.get('body') or '')
        atts += m.get('attachments') or []
    return {**msg, 'body': mail_html.clean(use), 'marked': use, 'plainBody': plain, 'htmlText': html_text, 'attachments': atts[:MAX_ATTACHMENTS]}


_OPENING = threading.local()


def _opened(att):
    """An e-mail attached as a file → the message; a .zip → its quotation files; None: the file as it is."""
    data, name = att.get('data') or b'', str(att.get('name') or '')
    low = name.lower()
    deep = getattr(_OPENING, 'deep', 0)
    if deep >= 3:
        return None
    _OPENING.deep = deep + 1
    try:
        if low.endswith('.eml') or low.endswith('.msg') and data[:8] == OLE:
            return read(data, name)
        if low.endswith('.zip') and data[:2] == b'PK':
            out = []
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for i in z.infolist():
                    n = i.filename.rsplit('/', 1)[-1]
                    if len(out) < 8 and not n.startswith('.') and re.search(r'\.(?:pdf|xlsx?|xlsm|csv|docx|png|jpe?g|tiff?)$', n, re.I) and 0 < i.file_size <= 25 * 1024 * 1024 and not i.flag_bits & 1:
                        got = z.read(i)
                        out.append({'name': n[:160], 'data': got, 'size': len(got), 'cid': ''})
            return out or None
    except Exception:  # noqa: BLE001 — it stays a file that cannot be read
        return None
    finally:
        _OPENING.deep = deep
    return None


def read_eml(blob):
    import ole_files
    msg = email.message_from_bytes(blob.lstrip(b'\xef\xbb\xbf\r\n '), policy=email.policy.default)
    if not (msg.get('From') or msg.get('Subject') or msg.get('Date') or msg.is_multipart()):
        raise ValueError('This is not an e-mail (.eml)')
    plain, html, atts, inner = [], [], [], []

    def walk(m):
        for part in (m.iter_parts() if m.is_multipart() else [m]):
            kind = part.get_content_type()
            if kind == 'message/rfc822':                              # forwarded as an attachment: its words follow
                try:
                    inner.append(read_eml(part.get_content().as_bytes()))
                except Exception:  # noqa: BLE001
                    pass
                continue
            if part.is_multipart():
                walk(part)
                continue
            name = part.get_filename()
            if kind == 'text/plain' and not name:
                plain.append(_text(part))
            elif kind == 'text/html' and not name:
                html.append(_text(part))
            else:
                data = part.get_payload(decode=True)
                if data and len(atts) < MAX_ATTACHMENTS:
                    ext = {'application/pdf': '.pdf', 'image/png': '.png', 'image/jpeg': '.jpg'}.get(kind, '')
                    atts.append({'name': str(name or 'attachment' + ext).strip()[:160], 'data': data, 'size': len(data), 'cid': str(part.get('Content-ID') or '').strip(' <>')})
    walk(msg)
    who, addr = email.utils.parseaddr(str(msg.get('From') or ''))
    try:
        when = email.utils.parsedate_to_datetime(str(msg.get('Date')))
        if when.tzinfo is not None:
            when = when.astimezone(datetime.timezone(datetime.timedelta(hours=8)))      # Malaysian time, as for .msg
        sent = when.strftime('%Y-%m-%d %H:%M')
    except Exception:  # noqa: BLE001
        sent = ''
    return whole({'subject': re.sub(r'\s+', ' ', str(msg.get('Subject') or '')).strip(), 'from': who.strip(), 'fromEmail': addr.strip(), 'to': str(msg.get('To') or '').strip()[:300],
                  'sent': sent, 'attachments': atts}, '\n'.join(plain), '\n'.join(ole_files._html_to_text(h, True) for h in html), inner)


def read(blob, name=''):
    import just_read
    return just_read.again('mail', blob, str(name or '')[-5:].lower(), lambda: _read(blob, name))      # 1D44


def _read(blob, name=''):
    if is_mail(blob, name) == 'eml':
        return read_eml(blob)
    import ole_files
    return ole_files.read_msg(blob)
