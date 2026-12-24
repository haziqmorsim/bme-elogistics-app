#!/usr/bin/env python3
"""Step 2, on the server: the folder made by export_from_cloud.py into this server's SQL Server and storage folder.

    import_to_vm.py <folder> [--replace] [--check]

Run by an administrator; reads the .env of the app for the database and DATA_DIR. The tables must be there and empty; --replace empties it first (for the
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
import sql_admin  # noqa: E402  (also finds engine.py)
import engine  # noqa: E402
import mssql_copy  # noqa: E402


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
    conf = engine.settings()
    if not a.check and running(int(conf.get('PORT') or 0)):
        raise SystemExit('The app is running. Stop it first:  Stop-Service elogistic-backend')
    cx = sql_admin.connect(conf, conf['DB_NAME'])
    wrong, folder = [], src / 'database'
    try:
        cur = cx.cursor()
        there = mssql_copy.rows_there(cur)
        if a.check:
            say('The database, compared with the export:')
            wrong = mssql_copy.compare(cur, folder, mssql_copy.plan(cur, folder)[2], say)
        else:
            if there and a.if_empty:
                say('The database has data already (%d rows): it is kept as it is.' % there)
                return 0
            if there and not a.replace:
                raise SystemExit('The database already has %d rows. Nothing was changed. To replace them with this export, add --replace.' % there)
            say('The database:' if not there else 'The database (%d rows are replaced):' % there)
            done = mssql_copy.load(cx, folder, say)
            if there:
                # what a rehearsal saved must not come back into the real data: its files are put aside, its working copy goes
                data = Path(conf['DATA_DIR'])
                if (data / 'files').is_dir() and any((data / 'files').iterdir()):
                    aside = data / ('files-before-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
                    os.replace(data / 'files', aside)
                    say('The files that were here before are in', aside)
                shutil.rmtree(data / 'run', ignore_errors=True)
    except RuntimeError as exc:
        say('\nNOT DONE, the database is as it was:', exc)
        return 1
    finally:
        cx.rollback()
        cx.close()
    say('The files:')
    bad = put_files(src / 'files', Path(conf['DATA_DIR']) / 'files', manifest['files'], a.check)
    if manifest.get('missing'):
        say('Already missing in the export:', len(manifest['missing']), 'file(s) — see REPORT.txt')
    if wrong or bad:
        say('\nNOT COMPLETE.', 'Tables: ' + ', '.join(wrong) if wrong else '', '%d file(s)' % bad if bad else '')
        return 1
    if a.check:
        say('\nOK: everything is the same as in the export.')
        return 0
    left = [x for x in json.loads((folder / 'schema.json').read_text(encoding='utf-8'))['tables'] if x['name'] in mssql_copy.LEFT_OUT]
    say('\nOK: %d tables, %d rows and %d files are the same as in the cloud.' % (len(done), sum(x['rows'] for x in done), len(manifest['files'])))
    for x in left:
        say('Left out on purpose: %s (%d rows), %s.' % (x['name'], x['rows'], mssql_copy.LEFT_OUT[x['name']]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
