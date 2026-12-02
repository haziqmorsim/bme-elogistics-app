"""V1C: the Windows OCR path end to end — persistent worker, base64 transport, two pictures at once, restart after a
crash, the pytesseract stand-in used by every reader, and the self-test. The PowerShell worker is replaced by a small
Python program that speaks the same protocol (answered by Tesseract), so this runs on any machine."""
import os
import sys
import tempfile
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
P = F = 0


def check(name, cond, info=''):
    global P, F
    if cond:
        P += 1
    else:
        F += 1
        print('FAIL', name, info)


try:
    import pytesseract  # noqa: F401
    pytesseract.get_tesseract_version()
except Exception:
    print('V1C OCR TESTS: skipped (Tesseract is not installed on this machine)')
    sys.exit(0)

os.environ['BM_OCR_WORKER_CMD'] = sys.executable + '|' + os.path.join('tests', 'fixtures', 'fake_winocr.py')
import ocr_engine as oe
REAL_TP = oe._tesseract_path
oe._tesseract_path = lambda: ''           # behave like a PC without Tesseract
st = oe.status(refresh=True)
check('no Tesseract -> Windows OCR worker', st['engine'] == 'windows' and st['version'] == 'en-US', st)
check('the worker stays running for the next pictures', oe._workers()[0].alive())
check('stand-in pytesseract installed', oe.install_fallback() is True)
import pytesseract as shim
check('readers get the stand-in', getattr(shim, '_bm_windows_ocr', False))
img = oe._test_image()
txt = shim.image_to_string(img)
check('picture text comes back through the worker', '450' in txt.replace(',', '') and 'INVOICE' in txt.upper(), txt)
d = shim.image_to_data(img, output_type=shim.Output.DICT)
check('word boxes in pytesseract form', len(d['text']) >= 4 and d['left'][0] >= 0 and set(d) >= {'left', 'top', 'width', 'height', 'conf', 'text', 'line_num'}, list(d))
rows = oe.rows_from_words(oe.windows_words(img))
check('rows rebuilt top to bottom', len(rows) == 2 and rows[0][0][4].upper().startswith('INVOICE'), rows)
st2 = oe.selftest(refresh=False)
check('self-test reads the test numbers', st2['ok'] and st2['engine'] == 'windows', st2)
# two pages at the same time (V1B parallel OCR) use two workers
from PIL import Image, ImageDraw
pics = []
for k in range(4):
    im = oe._test_image().copy()
    ImageDraw.Draw(im).rectangle((900, 200 + k, 910, 210 + k), fill='black')  # different picture, same text
    pics.append(im)
out = [None] * 4
ths = [threading.Thread(target=lambda i=i: out.__setitem__(i, shim.image_to_string(pics[i]))) for i in range(4)]
[t.start() for t in ths]
[t.join(60) for t in ths]
check('four pictures in parallel', all(o and '450' in o.replace(',', '') for o in out), out)
check('a second worker was started for parallel pages', sum(1 for w in oe._POOL if w.alive()) == 2, [w.alive() for w in oe._POOL])
# a crashed worker is restarted on the next picture
oe._POOL[0].p.kill()
oe._POOL[0].p.wait(5)
oe._WIN_CACHE.clear()
check('restart after a crash', '450' in shim.image_to_string(oe._test_image()).replace(',', ''))
# non-ASCII path (user names with Chinese / Malay characters)
dirp = tempfile.mkdtemp(prefix='bm_用户_')
pth = os.path.join(dirp, 'gambar_报价.png')
oe._test_image().save(pth)
lines, err = oe._run_ocr(os.path.abspath(pth))
check('non-ASCII picture path', lines and not err, err)
check('message names Windows OCR', 'Windows built-in OCR' in oe.message(), oe.message())
# Tesseract installed but unable to read (language data missing, broken install) -> Windows OCR takes over
real_pt = getattr(sys.modules.get('pytesseract'), '_real', None)
if real_pt is not None:
    sys.modules['pytesseract'] = real_pt
bad_dir = tempfile.mkdtemp(prefix='bm_badtess_')
bad_exe = os.path.join(bad_dir, 'tesseract')
with open(bad_exe, 'w') as fh:
    fh.write('#!/bin/sh\necho "Error opening data file eng.traineddata" >&2\nexit 1\n')
os.chmod(bad_exe, 0o755)
oe._tesseract_path = lambda: bad_exe
st = oe.status(refresh=True)
check('a broken Tesseract is still found first', st['engine'] == 'tesseract' and st['detail'] == bad_exe, st)
r = oe.selftest(refresh=True)
check('broken Tesseract -> Windows OCR takes over and reads', r['ok'] and r.get('fallbackFrom') == 'tesseract' and oe.status()['engine'] == 'windows', r)
check('readers then get the Windows OCR stand-in', getattr(sys.modules.get('pytesseract'), '_bm_windows_ocr', False))
check('message says Windows OCR is used instead of the broken Tesseract', 'used instead' in oe.message() and 'Tesseract' in oe.message(), oe.message())
oe._tesseract_path = lambda: ''
for w in oe._POOL:
    w.stop()
src = open('backend/ocr_engine.py', encoding='utf-8').read()
check('script passed as -EncodedCommand (no .ps1, no execution policy)', "'-EncodedCommand'" in src and '_ps_script' not in src)
check('pipe carries base64 only', 'FromBase64String' in oe._PS and 'B64 $w.Text' in oe._PS and 'OutputEncoding' not in oe._PS)
bat = open('START_HERE_WINDOWS.bat', encoding='utf-8', errors='replace').read()
check('starter runs the OCR self-test and installs Tesseract when needed', 'ocr_engine.py --selftest' in bat and 'UB-Mannheim.TesseractOCR' in bat)
check('starter never downloads Tesseract that is already installed', bat.find('ocr_engine.py --find') > 0 and bat.find('ocr_engine.py --find') < bat.find('winget install')
      and 'goto ocrfound' in bat and 'NOT downloaded again' in bat)

# Tesseract already on the PC is found where installers put it: registry (InstallDir / Uninstall entry), folders
import types as _t


class _K:
    def __init__(self, name):
        self.name = name

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


fake_dir = tempfile.mkdtemp(prefix='bm_tess_')
open(os.path.join(fake_dir, 'tesseract.exe'), 'w').close()
UN = 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall'
REG = {('HKLM', 'SOFTWARE\\Tesseract-OCR'): {'InstallDir': fake_dir},
       ('HKCU', UN): {'__subs__': ['Other app', '{7D3F}']},
       ('HKCU', UN + '\\Other app'): {'DisplayName': 'Other app', 'UninstallString': 'C:\\Other\\un.exe'},
       ('HKCU', UN + '\\{7D3F}'): {'DisplayName': 'Tesseract-OCR - open source OCR engine', 'UninstallString': '"D:\\Tools\\Tesseract-OCR\\uninstall.exe" /S'}}


def _open(root, path):
    r, base = (root.name, path) if '|' not in root.name else (root.name.split('|')[0], root.name.split('|')[1] + '\\' + path)
    if (r, base) not in REG:
        raise OSError('no key')
    return _K(r + '|' + base)


def _query(k, n):
    v = REG[tuple(k.name.split('|'))]
    if n not in v:
        raise OSError('no value')
    return v[n], 1


def _enum(k, i):
    subs = REG[tuple(k.name.split('|'))].get('__subs__', [])
    if i >= len(subs):
        raise OSError('end')
    return subs[i]


fake = _t.SimpleNamespace(HKEY_LOCAL_MACHINE=_K('HKLM'), HKEY_CURRENT_USER=_K('HKCU'), OpenKey=_open, QueryValueEx=_query, EnumKey=_enum)
dirs = oe._registry_dirs(fake)
check('registry: installer InstallDir and Uninstall entry, other apps ignored', dirs == [fake_dir, 'D:\\Tools\\Tesseract-OCR'], dirs)
check('registry is only read on Windows', oe._registry_dirs() == [] if os.name != 'nt' else True)
old_env, old_which, old_reg = os.environ.get('TESSERACT_CMD'), oe.shutil.which, oe._registry_dirs
try:
    os.environ['TESSERACT_CMD'] = fake_dir
    check('TESSERACT_CMD may name the folder', oe._candidate_paths()[0] == os.path.join(fake_dir, 'tesseract.exe'), oe._candidate_paths()[:2])
    os.environ.pop('TESSERACT_CMD')
    oe.shutil.which = lambda name: None
    oe._registry_dirs = lambda winreg=None: [fake_dir]
    check('found through the registry when it is not on PATH', REAL_TP() == os.path.join(fake_dir, 'tesseract.exe'), REAL_TP())
    oe._registry_dirs = lambda winreg=None: []
    check('nothing found -> empty (the starter may then install it)', REAL_TP() == '' or os.path.isfile(REAL_TP()), REAL_TP())
finally:
    oe.shutil.which, oe._registry_dirs = old_which, old_reg
    if old_env is not None:
        os.environ['TESSERACT_CMD'] = old_env
import subprocess as _sp
cp = _sp.run([sys.executable, 'backend/ocr_engine.py', '--find'], capture_output=True, text=True, timeout=60)
check('ocr_engine.py --find answers with the path and exit code', (cp.returncode == 0 and 'Tesseract found:' in cp.stdout) or (cp.returncode == 1 and 'not found' in cp.stdout), (cp.returncode, cp.stdout))
print(f'V1C OCR TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
