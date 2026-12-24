#!/usr/bin/env python3
"""Step 2, on the server: the folder made by export_from_cloud.py into this server's PostgreSQL and storage folder.

    import_to_vm.py <folder> [--replace] [--check]

Reads the .env of the app for the database and DATA_DIR. The database must be empty; --replace empties it first (for the
real copy after a rehearsal). All of the database or nothing: an error leaves it as it was. --check only compares."""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for _p in (HERE.parent, HERE.parent / 'backend'):
    if (_p / 'run_vm.py').is_file():
        sys.path.insert(0, str(_p))
import pg_copy  # noqa: E402
import run_vm  # noqa: E402


def say(*a):
    print(*a, flush=True)


def running(port):
    import socket
    try:
        socket.create_connection(('127.0.0.1', port), timeout=1).close()
        return True
    except OSError:
        return False


def put_files(src, dst, listing, check):
    bad = new = 0
    for i, (rel, (size, sha)) in enumerate(sorted(listing.items())):
        a, b = src / rel, dst / rel
        if b.is_file() and b.stat().st_size == size and hashlib.sha256(b.read_bytes()).hexdigest() == sha:
            pass
        elif check:
            bad += 1
            say('  missing or different:', rel)
        else:
            blob = a.read_bytes() if a.is_file() else b''
            if hashlib.sha256(blob).hexdigest() != sha:
                bad += 1
                say('  damaged while copying:', rel)
                continue
            b.parent.mkdir(parents=True, exist_ok=True)
            tmp = b.with_name(b.name + '.part')
            tmp.write_bytes(blob)
            os.replace(tmp, b)
            new += 1
        if (i + 1) % 200 == 0:
            say('  %d / %d' % (i + 1, len(listing)))
    say('  %d files, %d new, %d wrong' % (len(listing), new, bad))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('folder')
    ap.add_argument('--replace', action='store_true')
    ap.add_argument('--if-empty', action='store_true', help='do nothing when the database has tables already')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    src = Path(a.folder)
    if not (src / 'manifest.json').is_file():
        raise SystemExit('This folder is not complete (no manifest.json). Run the export again.')
    manifest = json.loads((src / 'manifest.json').read_text(encoding='utf-8'))
    conf = run_vm.settings()
    env = run_vm.program_environment(conf)
    import psycopg
    if not a.check and running(conf['_port']):
        raise SystemExit('The app is running. Stop it first:  Stop-Service elogistic-backend')
    with psycopg.connect(env['BOILERMECH_DATABASE_URL'], connect_timeout=15) as cx:
        there = pg_copy.existing(cx)
        cx.rollback()
        if a.check:
            say('The database, compared with the export:')
            pg_copy.prepare(cx)
            wrong = pg_copy.verify(cx, json.loads((src / 'database' / 'schema.json').read_text(encoding='utf-8')), say)
        else:
            if there and a.if_empty:
                say('The database has data already (%d tables): it is kept as it is.' % len(there))
                return 0
            if there and not a.replace:
                raise SystemExit('The database already has %d tables. Nothing was changed. To replace them with this export, add --replace.' % len(there))
            say('The database:' if not there else 'The database (%d tables are replaced):' % len(there))
            pg_copy.load(cx, src / 'database', say, replace=bool(there))
            wrong = []
            if there:
                # what a rehearsal saved must not come back into the real data: its files are put aside, its working copy goes
                data = Path(conf['DATA_DIR'])
                if (data / 'files').is_dir() and any((data / 'files').iterdir()):
                    aside = data / ('files-before-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
                    os.replace(data / 'files', aside)
                    say('The files that were here before are in', aside)
                shutil.rmtree(data / 'run', ignore_errors=True)
    say('The files:')
    bad = put_files(src / 'files', Path(conf['DATA_DIR']) / 'files', manifest['files'], a.check)
    if manifest.get('missing'):
        say('Already missing in the export:', len(manifest['missing']), 'file(s) — see REPORT.txt')
    if wrong or bad:
        say('\nNOT COMPLETE.', 'Tables: ' + ', '.join(wrong) if wrong else '', '%d file(s)' % bad if bad else '')
        return 1
    say('\nOK: %d tables, %d rows and %d files are the same as in the cloud.' % (manifest['tables'], manifest['rows'], len(manifest['files'])))
    return 0


if __name__ == '__main__':
    sys.exit(main())
