"""BoilerMech 1D06 · e-mails as files: .eml (the new Outlook, Gmail "Download message", Apple Mail, Thunderbird) read into the same
words as an Outlook .msg (ole_files.read_msg), and one door for both.

    is_mail(blob, name)  -> 'msg' / 'eml' / ''
    read(blob, name)     -> {'subject','from','fromEmail','to','sent','body','plainBody','htmlText','attachments':[{'name','data','size'}]}
Nothing is stored."""
import datetime
import email
import email.policy
import email.utils
import re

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
                    sub = part.get_content()
                    got = read_eml(sub.as_bytes())
                    inner.append('\nFrom: %s <%s>\nSent: %s\nSubject: %s\n\n%s' % (got['from'], got['fromEmail'], got['sent'], got['subject'], got['body']))
                    atts.extend(got['attachments'])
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
                    atts.append({'name': str(name or 'attachment' + ext).strip()[:160], 'data': data, 'size': len(data)})
    walk(msg)
    body = '\n'.join(plain).replace('\r\n', '\n').replace('\r', '\n').replace('\xa0', ' ')
    html_text = ole_files._html_to_text('\n'.join(html)) if html else ''
    # the text part puts every table cell on a line of its own: a message with a table is read from its HTML (as for .msg)
    use = html_text if html_text and (not body.strip() or re.search(r'(?m)^[^\n]*\t[^\n]*\t', html_text)) else body
    who, addr = email.utils.parseaddr(str(msg.get('From') or ''))
    try:
        when = email.utils.parsedate_to_datetime(str(msg.get('Date')))
        if when.tzinfo is not None:
            when = when.astimezone(datetime.timezone(datetime.timedelta(hours=8)))      # Malaysian time, as for .msg
        sent = when.strftime('%Y-%m-%d %H:%M')
    except Exception:  # noqa: BLE001
        sent = ''
    return {'subject': re.sub(r'\s+', ' ', str(msg.get('Subject') or '')).strip(), 'from': who.strip(), 'fromEmail': addr.strip(), 'to': str(msg.get('To') or '').strip()[:300],
            'sent': sent, 'body': use + ''.join(inner), 'plainBody': body, 'htmlText': html_text, 'attachments': atts}


def read(blob, name=''):
    if is_mail(blob, name) == 'eml':
        return read_eml(blob)
    import ole_files
    return ole_files.read_msg(blob)
