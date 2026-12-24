#!/usr/bin/env python3
"""Step 1, on a PC with internet: everything of BoilerMech Logistics out of the cloud, into one folder.

    export_from_cloud.py [--env <.env.supabase.postgres>] [--out <folder>] [--files-again]

Only reads: nothing in Supabase, the bucket or OneDrive is changed. Run it again at any time — files already fetched (and
checked) are kept, the database is written afresh. The settings are the ones the PC version of BoilerMech uses."""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pg_copy  # noqa: E402

APP = next((p for p in (HERE.parent / 'app', HERE.parent.parent / 'app', HERE / 'app') if (p / 'backend' / 'cloud_store.py').is_file()), None)


def read_env(p):
    out = {}
    for raw in Path(p).read_text(encoding='utf-8-sig').splitlines():
        line = raw.strip()
        if line and not line.startswith('#') and '=' in line:
            k, v = line.split('=', 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def find_env(given):
    home = Path.home() / '.boilermech'
    spots = [Path(given)] if given else [home / 'app.env.supabase.postgres', HERE / '.env.supabase.postgres', Path.cwd() / '.env.supabase.postgres']
    for p in spots:
        if p.is_file() and read_env(p).get('BOILERMECH_DATABASE_URL', '').startswith(('postgresql://', 'postgres://')):
            return p
    return None


def load_settings(env_file):
    e = read_env(env_file)
    keys = Path.home() / '.boilermech' / 'keys.env'
    if keys.is_file():
        for k, v in read_env(keys).items():
            e.setdefault(k, v)
    for k, v in e.items():
        if v and k.startswith(('BOILERMECH_DATABASE_URL', 'SUPABASE_', 'BM_STORAGE_', 'BM_ONEDRIVE_')):
            os.environ[k] = v
    return e


def say(*a):
    print(*a, flush=True)


class Files:
    """The stored files, wherever they are now: the bucket (Cloudflare R2 / Supabase Storage) and OneDrive."""

    def __init__(self, out):
        sys.path.insert(0, str(APP / 'backend'))
        import cloud_store
        import onedrive_store
        self.cs, self.od, self.out = cloud_store, onedrive_store, Path(out) / 'files'
        self.bucket = cloud_store.enabled()
        self.flow = bool(onedrive_store.settings().get('url'))

    def place(self, key):
        parts = key.split('/')
        if parts[0] == 'blobs':
            parts = ['blobs', parts[1][:2], parts[1]]
        return self.out.joinpath(*parts)

    def here(self, key, sha):
        p = self.place(key)
        return p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == sha

    def write(self, key, blob):
        p = self.place(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + '.part')
        tmp.write_bytes(blob)
        os.replace(tmp, p)

    def fetch(self, key, sha, drive):
        """The bytes, checked against their SHA-256; or None and why."""
        why = 'not found'
        tries = []
        if drive:
            tries.append(lambda: self.od._fetch(drive['id'], timeout=90))
        if self.bucket:
            tries.append(lambda: self.cs.get(key))
            if not key.startswith('blobs/'):
                tries.append(lambda: self.cs.get('blobs/' + sha))
        for get in tries:
            for wait in (0, 3):
                time.sleep(wait)
                try:
                    blob = get()
                except Exception as exc:  # noqa: BLE001
                    why = type(exc).__name__ + ': ' + str(exc)[:120]
                    continue
                if blob is None:
                    why = 'not found'
                    break
                if hashlib.sha256(blob).hexdigest() == sha:
                    return bytes(blob), ''
                why = 'changed or damaged where it is kept'
                break
        return None, why


STORAGE = (('BM_STORAGE_ENDPOINT', 'the address of the bucket (https://...r2.cloudflarestorage.com)'), ('BM_STORAGE_BUCKET', 'its name'),
           ('BM_STORAGE_KEY_ID', 'the access key id'), ('BM_STORAGE_SECRET', 'the secret access key'))


def ask_missing(files):
    """The keys that are not on this PC: typed here (not shown, not saved), or left out with Enter."""
    import getpass
    f = Files.__new__(Files)
    Files.__init__(f, '.')
    if not sys.stdin or not sys.stdin.isatty():
        return
    if any(d for _, _, d in files) and not f.flow:
        say('\n   Some invoices are kept in OneDrive, and the flow address is not known on this PC.')
        say('   It is in Power Automate: the flow "BoilerMech PDF", first step, HTTP URL. What you paste is not shown.')
        v = getpass.getpass('   Flow HTTP URL (or Enter to go on without): ').strip()
        if v:
            os.environ['BM_ONEDRIVE_FLOW_URL'] = v
    if any(not d for _, _, d in files) and not f.bucket:
        say('\n   The files are in the storage bucket, and its keys are not on this PC.')
        say('   They are in Vercel > the project > Settings > Environment Variables. What you paste is not shown.')
        for k, words in STORAGE:
            v = getpass.getpass('   %s, %s (or Enter to go on without): ' % (k, words)).strip()
            if not v:
                break
            os.environ[k] = v


def wanted(cx):
    """[(key, sha, OneDrive line or None)] — every stored file the records know."""
    have = set(pg_copy.existing(cx))
    drive, out, copies = {}, [], {}
    if 'bm_onedrive_files' in have:
        for sha, kind, item, name in pg_copy.rows(cx, 'SELECT sha256,kind,item_id,name FROM bm_onedrive_files'):
            if kind == 'pdf':
                drive[sha] = {'id': item, 'name': name}
            else:
                copies[sha] = {'id': item, 'name': name}
    listed, known = set(), set()
    if 'bm_cloud_files' in have:
        for path, sha in pg_copy.rows(cx, 'SELECT path,sha256 FROM bm_cloud_files WHERE deleted_at IS NULL ORDER BY path'):
            if path.startswith('backups/') or len(str(sha)) != 64:
                continue
            key = path if path.startswith('blobs/') else 'files/' + path
            out.append((key, sha, drive.get(sha)))
            listed.add(sha if path.startswith('blobs/') else '')
            known.add(sha)
    for sha, d in drive.items():
        if sha not in listed:
            out.append(('blobs/' + sha, sha, d))
    for sha, d in copies.items():                          # the Excel workbooks in OneDrive: only when they are nowhere else
        if sha not in known:
            out.append(('onedrive/' + re.sub(r'[\\/:*?"<>|]', '_', d['name'] or sha), sha, d))
    return out, have


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--env')
    ap.add_argument('--out')
    a = ap.parse_args()
    if APP is None:
        raise SystemExit('The program folder is missing next to this script.')
    env_file = find_env(a.env)
    while not env_file:
        typed = input('Where is your .env.supabase.postgres file? Drag it into this window and press Enter: ').strip().strip('"')
        if not typed:
            raise SystemExit('Stopped: no settings file.')
        env_file = find_env(typed)
        if not env_file:
            say('That file has no database address in it.')
    load_settings(env_file)
    say('Settings from', env_file)
    day = datetime.datetime.now().strftime('%Y%m%d')
    out = Path(a.out or Path.cwd() / ('elogistic-data-' + day))
    out.mkdir(parents=True, exist_ok=True)
    (out / 'manifest.json').unlink(missing_ok=True)       # only a finished folder has one
    import psycopg
    say('\n1. The database')
    with psycopg.connect(os.environ['BOILERMECH_DATABASE_URL'], connect_timeout=20, prepare_threshold=None, keepalives=1, keepalives_idle=30) as cx:
        s = pg_copy.dump(cx, out / 'database', say)
        files, have = wanted(cx)
        invoices = [r[0] for r in pg_copy.rows(cx, 'SELECT DISTINCT file_hash FROM invoice_pdf_library')] if 'invoice_pdf_library' in have else []
        inside = {r[0] for r in pg_copy.rows(cx, 'SELECT sha256 FROM bm_private_evidence_blobs')} if 'bm_private_evidence_blobs' in have else set()
        cx.rollback()
    if s['other']:
        say('   Not copied (made by Supabase, the program does not use them):', ', '.join(s['other'][:20]))
    say('\n2. The files (%d)' % len(files))
    if files:
        ask_missing(files)
    f = Files(out)
    say('   Bucket: %s · OneDrive: %s' % (f.cs.provider() if f.bucket else 'no keys found on this PC', 'yes' if f.flow else 'no flow address found'))
    lost, got, kept, size, t0 = [], 0, 0, 0, time.time()
    for i, (key, sha, drive) in enumerate(files):
        if f.here(key, sha):
            kept += 1
        else:
            twin = next((k for k, h, _ in files[:i] if h == sha and f.here(k, sha)), None)
            blob, why = (f.place(twin).read_bytes(), '') if twin else f.fetch(key, sha, drive)
            if blob is None:
                lost.append((key, why))
            else:
                f.write(key, blob)
                got += 1
                size += len(blob)
        if (i + 1) % 25 == 0 or i + 1 == len(files):
            say('   %d / %d · %d new (%.1f MB) · %d were here already · %d missing · %d s' % (i + 1, len(files), got, size / 1e6, kept, len(lost), time.time() - t0))
    known = {h for _, h, _ in files} | inside
    nowhere = [h for h in invoices if h not in known]
    listing = {p.relative_to(out / 'files').as_posix(): [p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest()]
               for p in sorted((out / 'files').rglob('*')) if p.is_file() and not p.name.endswith('.part')}
    report = ['BoilerMech Logistics — copied out of the cloud on ' + datetime.datetime.now().strftime('%d %b %Y, %H:%M'), '',
              'Database: %d tables, %d rows' % (len(s['tables']), sum(t['rows'] for t in s['tables'])),
              'Files: %d (%.1f MB)' % (len(listing), sum(v[0] for v in listing.values()) / 1e6)]
    if lost:
        report += ['', '%d file(s) could NOT be fetched:' % len(lost)] + ['  %s  (%s)' % x for x in lost]
    if nowhere:
        report += ['', '%d invoice PDF(s) are in the list but were not stored anywhere (already so in the cloud):' % len(nowhere)] + ['  ' + h for h in nowhere]
    (out / 'REPORT.txt').write_text('\n'.join(report) + '\n', encoding='utf-8')
    (out / 'manifest.json').write_text(json.dumps({'made': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'tables': len(s['tables']),
        'rows': sum(t['rows'] for t in s['tables']), 'files': listing, 'missing': [k for k, _ in lost]}, indent=1), encoding='utf-8')
    say('\n' + '\n'.join(report))
    say('\nThe folder to copy to the server:', out)
    if lost:
        say('\nCAREFUL: some files are missing (REPORT.txt). Run this again; if they stay missing, do not switch over yet.')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
