#!/usr/bin/env python3
"""The release for the company server:  python3.12 vm/build_release.py <version> <output folder> [--port 3010]

Makes  elogistic-<version>.zip        exactly frontend\\ and backend\\ (what deploy.ps1 on the server expects)
       elogistic-<version>.zip.sha256.txt
       server-setup\\                  what is needed once: the login service and the AI gateway
                                       of the server, WinSW, setup.ps1, the settings template
Everything the app needs is inside (the server has no internet): the npm packages, Python and its packages, Tesseract.
Node.js, SQL Server and IIS belong to the server. Each download has
a fixed address and a fixed SHA-256; a file that is not the expected one stops the build. No settings and no company data
go in: the program comes from the files git knows."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VM = ROOT / 'vm'
CACHE = Path(os.environ.get('BM_VM_CACHE') or Path.home() / '.cache' / 'elogistic-vm')
sys.path.insert(0, str(VM))
import build_web  # noqa: E402

GITHUB = 'https://github.com/'
PARTS = {
    'python': (GITHUB + 'astral-sh/python-build-standalone/releases/download/20251209/cpython-3.12.12%2B20251209-x86_64-pc-windows-msvc-install_only_stripped.tar.gz',
               '9ca7b9ab3d2a923504c1e5d36ab4e83ffb328269fd3e1407d71d42c9ea2278d2'),
    'tesseract': (GITHUB + 'tesseract-ocr/tesseract/releases/download/5.5.0/tesseract-ocr-w64-setup-5.5.0.20241111.exe',
                  'f3fc4236425b690c8be756f35793f77394ee004be0a6460a440c754d892f68bc'),
    'winsw': (GITHUB + 'winsw/winsw/releases/download/v2.15.0/WinSW-x64.exe',
              '224bc2a25e9a7897cd465fa77e1e042d8fe317e48ab45c6f8ae1f15452f8f99a'),
}
# robocopy (in setup.ps1 and deploy.ps1) leaves out a file whose size and time are the same as the one that is there: each
# release has a time of its own, so a change that keeps the size is never missed
BUILT = time.localtime()[:6]


def say(*a):
    print(*a, flush=True)


def fetch(name):
    url, sha = PARTS[name]
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / (name + '-' + url.rsplit('/', 1)[-1].replace('%2B', '+'))
    if not p.is_file():
        say('  fetching', name)
        subprocess.run(['curl', '-sSfL', '--retry', '3', '-o', str(p) + '.part', url], check=True)
        os.replace(str(p) + '.part', p)
    have = hashlib.sha256(p.read_bytes()).hexdigest()
    if sha and have != sha:
        p.unlink()
        raise SystemExit('%s is not the expected file (SHA-256 %s)' % (name, have))
    return p


def untar(p, dst):
    with tarfile.open(p) as t:
        t.extractall(dst, filter='data')


def python_folder(dst):
    tmp = dst.with_name('py-tmp')
    shutil.rmtree(tmp, ignore_errors=True)
    untar(fetch('python'), tmp)
    shutil.move(str(tmp / 'python'), dst)
    shutil.rmtree(tmp)
    for rel in ('include', 'libs', 'tcl', 'Scripts', 'share', 'Lib/test', 'Lib/idlelib', 'Lib/tkinter', 'Lib/turtledemo', 'Lib/ensurepip', 'Lib/lib2to3',
                'Lib/site-packages'):
        shutil.rmtree(dst / rel, ignore_errors=True)
    for pat in ('DLLs/_tk*', 'DLLs/tcl*', 'DLLs/tk*', '**/*.pdb', 'DLLs/_test*', 'DLLs/_ctypes_test*'):
        for p in dst.glob(pat):
            p.unlink()
    site = dst / 'Lib' / 'site-packages'
    wheels = CACHE / 'wheels'
    wheels.mkdir(exist_ok=True)
    say('  python packages for Windows')
    subprocess.run([sys.executable, '-m', 'pip', 'download', '-q', '--disable-pip-version-check', '-d', str(wheels), '--platform', 'win_amd64', '--python-version', '312',
                    '--only-binary=:all:', '-r', str(ROOT / 'app' / 'requirements.txt'), 'tzdata'], check=True)
    # SQL Server's own driver, with Microsoft's ODBC driver inside; what it needs only for sign-ins at Azure is left out
    subprocess.run([sys.executable, '-m', 'pip', 'download', '-q', '--disable-pip-version-check', '--no-deps', '-d', str(wheels), '--platform', 'win_amd64', '--python-version', '312',
                    '--only-binary=:all:', 'mssql-python==1.20.0', 'mssql-python-odbc==18.7.2.1'], check=True)
    names = {}
    for w in wheels.glob('*.whl'):
        key = w.name.split('-')[0].lower()
        names[key] = max(names.get(key, w), w, key=lambda x: x.stat().st_mtime)
    for w in names.values():
        with zipfile.ZipFile(w) as z:
            z.extractall(site)
        for d in site.glob('*.data'):
            for sub in ('purelib', 'platlib'):
                if (d / sub).is_dir():
                    shutil.copytree(d / sub, site, dirs_exist_ok=True)
            shutil.rmtree(d)
    return sorted(w.name for w in names.values())


def tesseract_folder(dst):
    tmp = dst.with_name('ts-tmp')
    shutil.rmtree(tmp, ignore_errors=True)
    subprocess.run(['7z', 'x', '-y', '-o' + str(tmp), str(fetch('tesseract'))], check=True, stdout=subprocess.DEVNULL)
    dst.mkdir()
    for p in [*tmp.glob('*.dll'), tmp / 'tesseract.exe']:
        shutil.copyfile(p, dst / p.name)
    shutil.copytree(ROOT / 'vercel_ocr' / 'tessdata', dst / 'tessdata')
    for lic in tmp.glob('doc/LICENSE*'):
        shutil.copyfile(lic, dst / lic.name)
    shutil.rmtree(tmp)


def zip_folder(src, dst, tops=None):
    with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(src.rglob('*')):
            if p.is_file():
                info = zipfile.ZipInfo(p.relative_to(src).as_posix(), BUILT)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                z.writestr(info, p.read_bytes())


def program(dst):
    """app/ as git knows it: no settings, no company files, no tests."""
    names = subprocess.run(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard', 'app'], cwd=ROOT, check=True, capture_output=True).stdout.decode().split('\0')
    for n in names:
        if not n or not (ROOT / n).is_file():
            continue
        rel = Path(n).relative_to('app')
        if rel.parts[0] in ('web', 'tests', 'tools', 'SUPABASE_MIGRATION', 'invoice_pdf_storage') or rel.suffix in ('.bat', '.ps1', '.example') or rel.name in ('Dockerfile', 'RUN_ALL_TESTS.py', 'vercel.json') \
                or rel.name.startswith('.env'):
            continue
        out = dst / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / n, out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('version')
    ap.add_argument('out')
    ap.add_argument('--port', type=int, default=3010)
    ap.add_argument('--share', default='\\\\<VM>', help='only for the instructions: where files are handed to the server')
    ap.add_argument('--login', default='<login>')
    a = ap.parse_args()
    if not re.fullmatch(r'\d+\.\d+\.\d+', a.version):
        raise SystemExit('The version is three numbers, for example 1.0.0')
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    work = out / 'work'
    shutil.rmtree(work, ignore_errors=True)
    backend, frontend = work / 'backend', work / 'frontend'
    backend.mkdir(parents=True)
    say('1. The program')
    program(backend / 'app')
    build_web.build(backend / 'app' / 'web')
    shutil.copytree(backend / 'app' / 'web', frontend)
    shutil.copytree(VM / 'move', backend / 'move', ignore=shutil.ignore_patterns('__pycache__', '*.bat'))
    for p in (VM / 'backend').glob('*.py'):
        shutil.copyfile(p, backend / p.name)
    port = lambda t: t.replace('127.0.0.1:3001', '127.0.0.1:%d' % a.port).replace('PORT=3001', 'PORT=%d' % a.port).replace('"port": 3001', '"port": %d' % a.port)
    (frontend / 'web.config').write_text(port((VM / 'deploy' / 'web.config').read_text(encoding='utf-8')), encoding='utf-8')
    commit = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    pack = json.loads((VM / 'backend' / 'package.json').read_text(encoding='utf-8'))
    pack.update(version=a.version, commit=commit)
    (backend / 'package.json').write_text(json.dumps(pack, indent=2) + '\n', encoding='utf-8')
    lock = json.loads((VM / 'backend' / 'package-lock.json').read_text(encoding='utf-8'))
    lock['version'] = lock['packages']['']['version'] = a.version
    (backend / 'package-lock.json').write_text(json.dumps(lock, indent=2) + '\n', encoding='utf-8')
    shutil.copyfile(VM / 'backend' / 'server.js', backend / 'server.js')
    for d in ('src', 'db'):
        shutil.copytree(VM / 'backend' / d, backend / d)
    subprocess.run(['npm', 'ci', '--omit=dev', '--ignore-scripts', '--no-audit', '--no-fund', '--silent'], cwd=backend, check=True)
    shutil.rmtree(backend / 'node_modules' / '.bin', ignore_errors=True)
    native = [p for p in (backend / 'node_modules').rglob('*.node')]
    if native:
        raise SystemExit('A package made for one kind of computer only: ' + str(native[0]))
    say('2. Python and Tesseract for Windows')
    wheels = python_folder(backend / 'python')
    tesseract_folder(backend / 'tesseract')
    say('3. Compiling')
    for folder in (backend / 'python' / 'Lib', backend / 'app', backend / 'move'):
        subprocess.run([shutil.which('python3.12') or sys.executable, '-m', 'compileall', '-q', '-j', '0', '--invalidation-mode', 'unchecked-hash' if folder.name == 'Lib' else 'checked-hash', '-x', r'lib2to3|bad_coding|badsyntax',
                        str(folder)], stdout=subprocess.DEVNULL)
    leaks = [p for p in work.rglob('*') if p.is_file() and (p.name.startswith('.env') or p.suffix in ('.msg', '.pfx', '.pem', '.key') and 'site-packages' not in p.parts)]
    if leaks:
        raise SystemExit('Settings or keys must not be in a release: ' + ', '.join(str(p.relative_to(work)) for p in leaks[:5]))
    say('4. The zip')
    name = 'elogistic-%s.zip' % a.version
    zip_folder(work, out / name)
    digest = hashlib.sha256((out / name).read_bytes()).hexdigest().upper()
    (out / (name + '.sha256.txt')).write_text('%s %s\n' % (digest, name), encoding='utf-8')
    say('5. The login service and the AI gateway')
    services = {}
    for part in ('auth', 'ai-gateway'):
        box = work.with_name('work-' + part)
        shutil.rmtree(box, ignore_errors=True)
        shutil.copytree(VM / part, box, ignore=shutil.ignore_patterns('node_modules', '.env'))
        subprocess.run(['npm', 'ci', '--omit=dev', '--ignore-scripts', '--no-audit', '--no-fund', '--silent'], cwd=box, check=True)
        shutil.rmtree(box / 'node_modules' / '.bin', ignore_errors=True)
        if any(box.rglob('*.node')) or any(p.name == '.env' for p in box.rglob('.env')):
            raise SystemExit(part + ': a package for one kind of computer only, or a .env file')
        services[part] = box
    say('6. What the server needs once')
    kit = out / 'server-setup'
    shutil.rmtree(kit, ignore_errors=True)
    kit.mkdir()
    shutil.copyfile(fetch('winsw'), kit / 'WinSW-x64.exe')
    for part, box in services.items():
        zip_folder(box, kit / (part + '.zip'))
        shutil.rmtree(box)
    (kit / 'platform').mkdir()
    for n in ('elogistic-backend.xml', 'deploy.json', 'env.example'):
        (kit / n).write_text(port((VM / 'deploy' / n).read_text(encoding='utf-8')), encoding='utf-8', newline='\r\n')
    for p in [*(VM / 'deploy').glob('*.ps1'), *(VM / 'deploy' / 'platform').glob('*.ps1')]:
        t = p.read_text(encoding='utf-8')
        if re.search(r'[^\x00-\x7f]', t):
            raise SystemExit(p.name + ': only plain letters (Windows PowerShell 5.1)')
        (kit / ('platform' if p.parent.name == 'platform' else '.') / p.name).write_text(t, encoding='ascii', newline='\r\n')
    for n in ('1 TAKE THE DATA OUT.bat', 'READ ME FIRST.txt'):
        t = (VM / 'move' / n).read_text(encoding='utf-8').replace('@SHARE@', a.share).replace('@LOGIN@', a.login)
        (out / n).write_text(t, encoding='utf-8-sig' if n.endswith('.txt') else 'ascii', newline='\r\n')
    shutil.rmtree(work)
    say('%s  %.0f MB\nSHA256 %s\nPackages: %s' % (out / name, (out / name).stat().st_size / 1e6, digest, ', '.join(w.split('-')[0] + ' ' + w.split('-')[1] for w in wheels)))


if __name__ == '__main__':
    main()
