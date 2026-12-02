"""Compose review drafts in local Windows classic Outlook, never send mail.

No mailto fallback: the Windows default mail client may be New Outlook.
Only used by the loopback-only POST route in server.py.
"""
import base64
import os
import re
import subprocess
import sys

EMAIL = re.compile(r'^[^\s@,;]+@[^\s@,;]+\.[^\s@,;]+$')


def _ps_utf8(value):
    encoded = base64.b64encode(value.encode('utf-8')).decode('ascii')
    return "[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('%s'))" % encoded


def open_draft(to, subject, body):
    if sys.platform != 'win32':
        raise RuntimeError('Classic Outlook desktop integration is available only on Windows.')
    if not isinstance(to, str) or not EMAIL.fullmatch(to) or len(to) > 254:
        raise ValueError('Enter one valid recipient email address.')
    if not isinstance(subject, str) or not isinstance(body, str) or len(subject)>220 or len(body)>8000:
        raise ValueError('Invalid email draft content.')
    # Classic Outlook supports the Outlook.Application COM object, New Outlook does not.
    # Do NOT invoke mailto:, Outlook web, a default-browser handler, or auto-Send().
    script = ("$ErrorActionPreference='Stop'; "
              "$o=New-Object -ComObject Outlook.Application; "
              "$m=$o.CreateItem(0); "
              "$m.To="+_ps_utf8(to)+"; "
              "$m.Subject="+_ps_utf8(subject)+"; "
              "$m.Body="+_ps_utf8(body)+"; "
              "$m.Display(); 'CLASSIC_OUTLOOK_DRAFT_OPENED'")
    encoded = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
    try:
        result = subprocess.run(
            ['powershell.exe','-NoProfile','-NonInteractive','-EncodedCommand',encoded],
            capture_output=True, text=True, timeout=30,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except (OSError, subprocess.TimeoutExpired) as e:
        raise RuntimeError('Could not start classic Outlook. Open Outlook 2019 on this PC and try again.') from e
    if result.returncode != 0 or 'CLASSIC_OUTLOOK_DRAFT_OPENED' not in result.stdout:
        raise RuntimeError('Classic Outlook 2019 COM is unavailable. Check that Outlook (classic) is installed and configured under your Windows user. No email was sent.')
    return {'draftOpened':True,'client':'Outlook classic (Windows COM)','sent':False}
