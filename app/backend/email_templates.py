"""V1C·16 — the BoilerMech e-mail design, one look for every e-mail:

  · the approval notifications the app sends (AI Verification, Quotation) and the sign-up / password codes;
  · the six Supabase Authentication templates (Confirm sign up, Invite user, Magic link, Change e-mail address,
    Reset password, Reauthentication) — pasted into Supabase → Authentication → Emails → Templates.

E-mail-safe HTML only: tables, inline styles, no pictures to download, no scripts, a plain-text part beside it.
Everything that comes from a record is escaped; the Supabase {{ .Variables }} are left exactly as Supabase expects.
"""
import html

NAVY, INK, MUTED, LINE, TEAL, BLUE, PAPER = '#0b1f3a', '#0f2743', '#4b6a8f', '#dbe6f3', '#0d9488', '#1c64d6', '#f2f6fb'
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"


def esc(v):
    return html.escape(str(v if v is not None else ''), quote=True)


LOGO_CID = 'cid:bm-logo'   # V1C·20: the BoilerMech Energy logo travels inside the e-mail (no outside picture to block)
LOGO_URL = 'https://ovfqhqwbfhjnxmtcktnh.supabase.co/storage/v1/object/public/email-assets/boilermech-energy-logo.png'   # Supabase e-mails


def layout(title, intro='', rows=(), button=None, code=None, note='', eyebrow='BoilerMech Logistics', preheader='', raw=False, logo=LOGO_CID):
    """One e-mail. With raw=True the texts are trusted template text (the Supabase {{ .Variables }} stay as they are).

    V1C·18: built for Outlook on Windows too (it draws e-mail with Word): every box is a table cell with bgcolor and
    padding, a fixed 560 px width for Outlook, the button is a coloured cell (no padding on the link), and text has a set
    line height — the same picture in Outlook, Gmail, Apple Mail and on phones."""
    e = (lambda v: str(v)) if raw else esc
    txt = f'font-family:{FONT};mso-line-height-rule:exactly'
    rows_html = ''.join(
        f'<tr><td width="34%" valign="top" style="{txt};padding:9px 10px 9px 0;border-bottom:1px solid {LINE};color:{MUTED};font-size:13px;line-height:19px">{e(k)}</td>'
        f'<td valign="top" style="{txt};padding:9px 0;border-bottom:1px solid {LINE};color:{INK};font-size:14px;line-height:20px;font-weight:600">{e(v)}</td></tr>'
        for k, v in rows if v not in (None, ''))
    btn = ''
    if button:
        text, url = button
        btn = (f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:0"><tr><td height="24" style="font-size:0;line-height:0">&nbsp;</td></tr><tr>'
               f'<td align="center" valign="middle" bgcolor="{TEAL}" style="border-radius:12px;background:{TEAL};background-image:linear-gradient(135deg,{TEAL},{BLUE});padding:13px 26px">'
               f'<a href="{e(url)}" target="_blank" style="{txt};display:inline-block;font-size:15px;line-height:20px;font-weight:700;color:#ffffff;text-decoration:none">{e(text)}&nbsp;&rarr;</a></td></tr></table>'
               f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td style="{txt};padding-top:10px;font-size:12px;line-height:18px;color:{MUTED}">'
               f'If the button does not open, copy this link into your browser:<br><a href="{e(url)}" style="color:{BLUE};word-break:break-all">{e(url)}</a></td></tr></table>')
    code_html = ''
    if code:
        code_html = (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td height="20" style="font-size:0;line-height:0">&nbsp;</td></tr>'
                     f'<tr><td align="center" bgcolor="{PAPER}" style="background:{PAPER};border:1px solid {LINE};border-radius:14px;padding:16px 0;'
                     f'font-family:Consolas,ui-monospace,Menlo,monospace;mso-line-height-rule:exactly;font-size:30px;line-height:36px;font-weight:800;letter-spacing:8px;color:{NAVY}">{e(code)}</td></tr></table>')
    rows_block = (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border-top:1px solid {LINE}">{rows_html}</table>'
                  if rows_html else '')
    note_block = (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td height="22" style="font-size:0;line-height:0">&nbsp;</td></tr>'
                  f'<tr><td bgcolor="{PAPER}" style="{txt};background:{PAPER};border-radius:12px;padding:12px 14px;font-size:12.5px;line-height:19px;color:{MUTED}">{e(note)}</td></tr></table>'
                  if note else '')
    return f"""<!doctype html>
<html lang="en" xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light"><meta name="supported-color-schemes" content="light">
<title>{e(title)}</title>
<!--[if mso]><style>table,td,a,h1,p{{font-family:'Segoe UI',Arial,sans-serif!important}}</style><![endif]--></head>
<body style="margin:0;padding:0;background:{PAPER};-webkit-text-size-adjust:100%;-ms-text-size-adjust:100%">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;mso-hide:all">{e(preheader or intro)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="{PAPER}" style="background:{PAPER}"><tr><td align="center" style="padding:28px 12px">
<!--[if mso]><table role="presentation" width="560" cellpadding="0" cellspacing="0" border="0"><tr><td><![endif]-->
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:560px">
 <tr><td style="padding:0 4px 14px">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>
   <td valign="bottom" width="140"><img src="{logo}" width="132" height="95" alt="BoilerMech Energy" style="display:block;border:0;outline:none;text-decoration:none;width:132px;height:95px"></td>
   <td valign="bottom" align="right" style="{txt};padding-bottom:6px;font-size:11px;line-height:16px;font-weight:700;letter-spacing:2px;text-transform:uppercase;color:{MUTED}">Logistics system</td>
  </tr></table></td></tr>
 <tr><td bgcolor="#ffffff" style="background:#ffffff;border:1px solid {LINE};border-radius:18px;overflow:hidden">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
   <tr><td height="5" bgcolor="{TEAL}" style="height:5px;font-size:0;line-height:0;background:{TEAL};background-image:linear-gradient(90deg,{TEAL},{BLUE},{NAVY})">&nbsp;</td></tr>
   <tr><td style="padding:26px 30px 30px">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
     <tr><td style="{txt};font-size:11px;line-height:16px;font-weight:700;letter-spacing:2px;text-transform:uppercase;color:{TEAL}">{e(eyebrow)}</td></tr>
     <tr><td style="{txt};padding:8px 0 10px;font-size:23px;line-height:29px;font-weight:800;color:{NAVY}">{e(title)}</td></tr>
     {f'<tr><td style="{txt};padding-bottom:16px;font-size:15px;line-height:23px;color:{INK}">{e(intro)}</td></tr>' if intro else ''}
     {f'<tr><td>{code_html}</td></tr>' if code_html else ''}
     {f'<tr><td>{rows_block}</td></tr>' if rows_block else ''}
     {f'<tr><td>{btn}</td></tr>' if btn else ''}
     {f'<tr><td>{note_block}</td></tr>' if note_block else ''}
    </table></td></tr></table></td></tr>
 <tr><td align="center" style="padding:16px 8px 0;{txt};font-size:11.5px;line-height:18px;color:{MUTED}">
  <b style="color:{NAVY}">BoilerMech Energy</b> &middot; Logistics system &middot; invoices, quotations and packing lists<br>This e-mail was sent automatically by the BoilerMech company system. Please do not reply to it.</td></tr>
</table>
<!--[if mso]></td></tr></table><![endif]-->
</td></tr></table></body></html>"""


# ── e-mails the app sends ──────────────────────────────────────────────────────────────────────────────
def notice(name, title, body, link='', todo='', act=False, button_text='Open in BoilerMech'):
    """An approval step: who waits for what. `body` is the notification text (first line, then "Label: value" lines).
    V1C·19: `todo` says what this person must do (approve or reject, correct and send again …)."""
    rows = []
    for x in str(body or '').split('\n'):
        if x.strip():
            k, sep, v = x.partition(': ')
            rows.append((k, v) if sep else ('', x))
    intro = f'Hello {name}, ' + ('this is waiting for you.' if 'waiting' in title or act else 'here is an update on an approval step.')
    if todo:
        intro += ' ' + str(todo)
    return layout(title, intro,
                  rows=rows,
                  button=(button_text or 'Open in BoilerMech', link) if link else None,
                  note='You receive this because an approval step in BoilerMech is waiting for you or has changed. You can also see it under “Approvals” at the top of the system.',
                  eyebrow='Action needed' if act else 'Approval update', preheader=(str(todo) or title))


def code(code_value, purpose, name='', account='', link=''):
    """V1C·20: built like the approval e-mails (greeting, table, button, note) — the code is a row of the table."""
    reg = purpose == 'registration'
    who = name or 'there'
    return layout('Confirm your e-mail address' if reg else 'Your sign-in help request',
                  f'Hello {who}, ' + ('here is the number for your BoilerMech registration.' if reg
                                      else 'here is the number you asked for on the BoilerMech sign-in help page.'),
                  rows=(('Number', code_value), ('Account', account), ('Valid', '10 minutes, once')),
                  button=('Open BoilerMech', link) if link else None,
                  note='Type the number on the page that asked for it. If you did not ask for it, ignore this e-mail — nothing changes.',
                  eyebrow='Account', preheader=('Your BoilerMech registration' if reg else 'Your BoilerMech request'))


def account_request(admin_name, name, mail, verified, link=''):
    """V1C·20: to the administrators — someone registered and waits for approval."""
    return layout('New registration waiting for you', f'Hello {admin_name}, someone registered for BoilerMech and waits for your approval.',
                  rows=(('Name', name), ('E-mail', mail), ('E-mail verified', 'Yes' if verified else 'Not yet (you confirm the person)')),
                  button=('Open User Management', link) if link else None,
                  note='Approve the registration and choose the role (User, Manager or COO), or reject it.', eyebrow='Action needed', preheader=f'{name} registered')


def account_decision(name, approved, role='', note='', link=''):
    """V1C·20: to the person who registered — approved (with the role) or not."""
    if approved:
        return layout('Your BoilerMech account is active', f'Hello {name}, your administrator approved your registration.',
                      rows=(('Role', role),), button=('Sign in to BoilerMech', link) if link else None,
                      note='Sign in with your e-mail address and the password you chose when you registered.', eyebrow='Account', preheader='Your account is active')
    return layout('Your registration was not approved', f'Hello {name}, your administrator did not approve your BoilerMech registration.',
                  rows=(('Note', note),) if note else (), note='If you think this is a mistake, please contact your administrator.',
                  eyebrow='Account', preheader='About your registration')



def account(title, name, intro, rows=(), link='', button='Open BoilerMech', note='', eyebrow='Account'):
    """1C23: the other account e-mails — registration received, welcome, password changed, sign-in blocked, account changed."""
    return layout(title, f'Hello {name}, {intro}', rows=tuple((k, v) for k, v in rows if v),
                  button=(button, link) if link else None,
                  note=note or 'If you did not expect this e-mail, please tell your administrator.', eyebrow=eyebrow, preheader=title)


def invitation(name, inviter, role, link, days=7):
    """V1C22: the BoilerMech invitation — the person opens the link and chooses a password; nobody else sets it."""
    return layout('You are invited to BoilerMech', f'Hello {name}, {inviter} invited you to BoilerMech Logistics.',
                  rows=(('Role', role), ('Link valid for', f'{days} days, works once')),
                  button=('Create my account', link),
                  note='The page asks you to choose a password. After that, sign in with your e-mail address and that password. '
                       'If you were not expecting this invitation, ignore this e-mail.',
                  eyebrow='Invitation', preheader=f'{inviter} invited you to BoilerMech')

# ── Supabase Authentication → Emails → Templates ───────────────────────────────────────────────────────
SUPABASE = [
    # V1C·20: BoilerMech registration asks Supabase for a code — the person types it on the BoilerMech page (no link to press)
    ('confirmation', 'Confirm sign up', 'Your BoilerMech verification code',
     dict(title='Confirm your e-mail address', intro='Welcome to BoilerMech Logistics. Enter this code on the BoilerMech registration page to confirm that {{ .Email }} is your address:',
          code='{{ .Token }}', note='The code works once and expires in 1 hour. After this, your administrator activates your account. If you did not register, ignore this e-mail.', eyebrow='Registration')),
    ('invite', 'Invite user', 'You are invited to BoilerMech Logistics',
     dict(title='You are invited to BoilerMech', intro='You have been invited to BoilerMech Logistics — invoices, quotations and packing lists in one place. Accept the invitation to set up your account.',
          button=('Accept the invitation', '{{ .ConfirmationURL }}'), note='The invitation was sent to {{ .Email }}. If you were not expecting it, you can ignore this e-mail.', eyebrow='Invitation')),
    ('magic_link', 'Magic link or OTP', 'Your BoilerMech verification code',
     dict(title='Your BoilerMech code', intro='Enter this code on the BoilerMech page that asked for it:', code='{{ .Token }}',
          note='The code works once and expires in 1 hour. Do not share it. If you did not ask for it, ignore this e-mail.', eyebrow='Verification')),
    ('email_change', 'Change email address', 'Confirm your new e-mail address',
     dict(title='Confirm your new e-mail address', intro='You asked to change the e-mail address of your BoilerMech account from {{ .Email }} to {{ .NewEmail }}.',
          button=('Confirm the change', '{{ .ConfirmationURL }}'), note='If you did not ask for this change, do not press the button and tell your administrator.', eyebrow='Account')),
    ('recovery', 'Reset password', 'Reset your BoilerMech password',
     dict(title='Reset your password', intro='We received a request to reset the password of {{ .Email }}. Choose a new password with the button below.',
          button=('Choose a new password', '{{ .ConfirmationURL }}'), note='If you did not ask for this, ignore this e-mail — your password stays as it is.', eyebrow='Account')),
    ('reauthentication', 'Reauthentication', 'Your BoilerMech confirmation code',
     dict(title='Confirm it is you', intro='Enter this code in BoilerMech to confirm the change you are making:', code='{{ .Token }}',
          note='The code expires soon. If you did not ask for it, change your password and tell your administrator.', eyebrow='Security')),
]


def supabase_templates():
    """[{key, name (as on the Supabase page), subject, html}] — paste each into Authentication → Emails → Templates."""
    return [{'key': k, 'name': n, 'subject': subj, 'html': layout(raw=True, preheader=subj, logo=LOGO_URL, **kw)} for k, n, subj, kw in SUPABASE]
