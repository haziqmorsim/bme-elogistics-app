"""V1C·20 — the e-mail settings survive a new version.

Until now the mail account lived only in .env.mail inside the program folder. A new version is a new folder, so the
server forgot the account ("E-mail is not set up on the server yet") until the file was copied by hand.

Now the settings are also kept in the Supabase database (table bm_app_settings, key 'mail'), encrypted with a key made
from the database address that every BoilerMech folder already has in .env.postgres. At start-up:
  1. .env.mail here and set up        → copied into the database (so the next version finds it)
  2. no .env.mail here                → taken from the database and written to .env.mail
  3. nothing in the database either   → the newest .env.mail of an older BoilerMech folder next to this one is used
The password never appears in a log, an answer of the server or the admin page.
"""
import base64
import datetime
import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path

import db_backend as db

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
KEY_NAME = 'mail'
_cache = {'at': 0.0, 'value': None}


def _key():
    url = os.environ.get('BOILERMECH_DATABASE_URL', '').strip()
    if not url:
        return None
    return hashlib.sha256(b'boilermech-mail-v1\0' + url.encode('utf-8')).digest()


def _stream(key, nonce, n):
    out, i = b'', 0
    while len(out) < n:
        out += hmac.new(key, nonce + i.to_bytes(4, 'big'), hashlib.sha256).digest()
        i += 1
    return out[:n]


def seal(data):
    key = _key()
    if not key:
        raise RuntimeError('no database address')
    raw = json.dumps(data, ensure_ascii=False).encode('utf-8')
    nonce = secrets.token_bytes(16)
    ct = bytes(a ^ b for a, b in zip(raw, _stream(key, nonce, len(raw))))
    tag = hmac.new(key, b'tag' + nonce + ct, hashlib.sha256).digest()[:16]
    return 'v1.' + base64.urlsafe_b64encode(nonce + tag + ct).decode('ascii')


def unseal(text):
    key = _key()
    if not key or not str(text or '').startswith('v1.'):
        return None
    try:
        blob = base64.urlsafe_b64decode(text[3:].encode('ascii'))
    except (ValueError, TypeError):
        return None
    nonce, tag, ct = blob[:16], blob[16:32], blob[32:]
    if not hmac.compare_digest(tag, hmac.new(key, b'tag' + nonce + ct, hashlib.sha256).digest()[:16]):
        return None   # another database, or changed by hand
    try:
        return json.loads(bytes(a ^ b for a, b in zip(ct, _stream(key, nonce, len(ct)))).decode('utf-8'))
    except ValueError:
        return None


def _open(database=None):
    conn = db.connect(database or DB, timeout=10)
    conn.execute('''CREATE TABLE IF NOT EXISTS bm_app_settings (
        key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL)''')
    return conn


def save(config, database=None):
    """Keep the mail settings (a dict of .env.mail keys) in the database."""
    value = seal({k: v for k, v in config.items() if isinstance(v, str)})
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    with _open(database) as conn:
        conn.execute('''INSERT INTO bm_app_settings(key,value,updated_at) VALUES(?,?,?)
            ON CONFLICT (key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at''', (KEY_NAME, value, now))
        conn.commit()
    _cache.update(at=time.monotonic(), value=dict(config))


def load(database=None, max_age=60):
    """The mail settings kept in the database, or {} — cached for a minute, never raises."""
    if _cache['value'] is not None and time.monotonic() - _cache['at'] < max_age:
        return dict(_cache['value'])
    value = {}
    try:
        with _open(database) as conn:
            row = conn.execute('SELECT value FROM bm_app_settings WHERE key=?', (KEY_NAME,)).fetchone()
        value = (unseal(row[0]) if row else None) or {}
    except Exception:   # noqa: BLE001 — no database: simply nothing kept
        value = {}
    _cache.update(at=time.monotonic(), value=value)
    return dict(value)


def read_file(path):
    config = {}
    try:
        for line in Path(path).read_text(encoding='utf-8-sig').splitlines():
            if '=' in line and not line.strip().startswith('#'):
                k, v = line.split('=', 1)
                config[k.strip()] = v.strip()
    except OSError:
        pass
    return config


def older_files(here):
    """.env.mail of older BoilerMech folders next to this one (newest first). Looks only in folders named BoilerMech…"""
    here = Path(here).resolve()
    found, seen = [], set()
    roots = [p for p in (here.parent.parent, here.parent.parent.parent) if p and p != p.parent]
    for root in roots:
        try:
            kids = [k for k in root.iterdir() if k.is_dir() and 'boilermech' in k.name.lower()]
        except OSError:
            continue
        for kid in kids[:200]:
            base_depth = len(kid.parts)
            for dirpath, dirnames, filenames in os.walk(kid):
                if len(Path(dirpath).parts) - base_depth >= 3:
                    dirnames[:] = []
                dirnames[:] = [d for d in dirnames if not d.startswith('.') and d not in ('node_modules', '__pycache__', 'tests')]
                if '.env.mail' in filenames:
                    f = (Path(dirpath) / '.env.mail').resolve()
                    if f.parent != here and f not in seen:
                        seen.add(f)
                        try:
                            found.append((f.stat().st_mtime, f))
                        except OSError:
                            pass
    return [f for _, f in sorted(found, reverse=True)]


def _usable(c):
    if c.get('MAIL_MODE') == 'flow':   # 1C23: Power Automate
        return bool(c.get('PA_FLOW_URL', '').startswith('https://') and c.get('SMTP_FROM'))
    need = ('GRAPH_TENANT', 'GRAPH_CLIENT_ID', 'GRAPH_CLIENT_SECRET', 'SMTP_FROM') if c.get('MAIL_MODE') == 'graph' else \
        ('SMTP_HOST', 'SMTP_PORT', 'SMTP_USER', 'SMTP_PASSWORD', 'SMTP_FROM')
    return all(c.get(k) and 'CHANGE_ME' not in c.get(k) for k in need)


def signs_in(c, timeout=8):
    """Sign in to the mail server without sending anything (True / False). Microsoft Graph: not checked here."""
    if c.get('MAIL_MODE') in ('graph', 'flow'):
        return True
    import smtplib
    import ssl
    try:
        port = int(c.get('SMTP_PORT') or 587)
        ctx = ssl.create_default_context()
        if c.get('SMTP_SECURITY', 'starttls') == 'ssl':
            server = smtplib.SMTP_SSL(c['SMTP_HOST'], port, timeout=timeout, context=ctx)
        else:
            server = smtplib.SMTP(c['SMTP_HOST'], port, timeout=timeout)
            server.ehlo()
            server.starttls(context=ctx)
            server.ehlo()
        try:
            server.login(c['SMTP_USER'], c['SMTP_PASSWORD'])
            return True
        finally:
            try:
                server.quit()
            except Exception:   # noqa: BLE001
                pass
    except Exception:   # noqa: BLE001
        return False


def write_file(path, config):
    lines = ['# BoilerMech e-mail (approval notifications, sign-up codes). Restored from the database. Keep private — do not forward.']
    lines += [f'{k}={v}' for k, v in config.items() if k and '\n' not in str(v)]
    Path(path).write_text('\n'.join(lines) + '\n', encoding='utf-8')
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def sync_on_start(mail_file, database=None):
    """Returns what happened, in words for the start-up window (never the password)."""
    mail_file = Path(mail_file)
    here = read_file(mail_file) if mail_file.is_file() else {}
    if _usable(here):
        try:
            if load(database, max_age=0) != here:
                save(here, database)
            return 'E-mail settings: saved in the database too (a new version finds them by itself).'
        except Exception as exc:   # noqa: BLE001
            return f'E-mail settings: in .env.mail (could not keep a copy in the database: {type(exc).__name__}).'
    kept = load(database, max_age=0)
    if _usable(kept):
        write_file(mail_file, kept)
        return 'E-mail settings: taken from the database (' + kept.get('SMTP_FROM', '') + ').'
    usable = [(f, read_file(f)) for f in older_files(mail_file.parent)[:8]]
    usable = [(f, c) for f, c in usable if _usable(c)]
    # V1C·20: several older folders (one half-way through a change of account): take the first that really signs in
    for f, c in usable[:5]:
        if signs_in(c):
            usable = [(f, c)]
            break
    for f, old in usable[:1]:
        write_file(mail_file, old)
        try:
            save(old, database)
        except Exception:   # noqa: BLE001
            pass
        return 'E-mail settings: taken from the older BoilerMech folder ' + str(f.parent) + '.'
    return 'E-mail settings: not set up yet (User Management → E-mail notifications).'
