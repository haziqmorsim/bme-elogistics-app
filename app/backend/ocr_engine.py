"""V1C: one OCR entry point for the whole system.

Order:
  1. Tesseract (best accuracy, page-layout modes) — found on PATH, TESSERACT_CMD or the usual Windows folders.
  2. Windows' own OCR (Windows 10 / 11, Windows.Media.Ocr through Windows PowerShell) — nothing to install.
  3. None — every caller gets a clear reason instead of an empty result.

When Tesseract is missing but Windows OCR works, a small stand-in module named ``pytesseract`` is put in place, so the
existing invoice, quotation and e-mail readers keep calling ``pytesseract.image_to_string`` / ``image_to_data`` and are
answered by Windows OCR. Text lines are rebuilt from the word boxes (top to bottom, left to right), which is how the
table readers expect a page to look.
"""
import base64
import hashlib
import ntpath
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types

_LOCK = threading.Lock()
_STATE = {'checked': False, 'engine': 'none', 'detail': '', 'version': ''}
_WIN_CACHE = {}

TESSERACT_PATHS = [
    os.environ.get('TESSERACT_CMD', ''),
    os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Tesseract-OCR', 'tesseract.exe'),
    os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'Tesseract-OCR', 'tesseract.exe'),
    os.path.join(os.environ.get('PROGRAMFILES', ''), 'Tesseract-OCR', 'tesseract.exe'),
    os.path.join(os.environ.get('PROGRAMFILES(X86)', ''), 'Tesseract-OCR', 'tesseract.exe'),
    os.path.join(os.environ.get('PROGRAMDATA', ''), 'chocolatey', 'bin', 'tesseract.exe'),
    os.path.join(os.path.expanduser('~'), 'scoop', 'shims', 'tesseract.exe'),
    os.path.join(os.path.expanduser('~'), 'AppData', 'Local', 'Tesseract-OCR', 'tesseract.exe'),
]

# Windows PowerShell 5.1 worker: started once, then reads picture paths from stdin (base64 UTF-8, one per line) and
# answers each with word lines and "__END__":   W <tab> line-no <tab> x <tab> y <tab> width <tab> height <tab> base64(text)
# Everything that crosses the pipe is ASCII (base64), so console code pages and user names with Chinese or Malay
# characters cannot garble it. The script is passed with -EncodedCommand: no .ps1 file, so the execution policy
# of the PC does not apply.
_PS = r"""
$ErrorActionPreference = 'Stop'
function Emit([string]$s) { [Console]::Out.WriteLine($s); [Console]::Out.Flush() }
function B64([string]$s) { [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes([string]$s)) }
try {
  Add-Type -AssemblyName System.Runtime.WindowsRuntime
  $null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
  $null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
  $null = [Windows.Foundation.IAsyncOperation`1, Windows.Foundation, ContentType = WindowsRuntime]
  $null = [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Foundation, ContentType = WindowsRuntime]
  $null = [Windows.Storage.Streams.RandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]
  $asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
  function Await($op, [Type]$type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $null = $t.Wait(-1); $t.Result }
  $engine = $null
  try { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage((New-Object Windows.Globalization.Language 'en-US')) } catch { $engine = $null }
  if ($engine -eq $null) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
  if ($engine -eq $null) { Emit ('E' + "`t" + (B64 'no OCR language is installed in Windows')); Emit '__END__'; exit 3 }
  Emit ('READY' + "`t" + $engine.RecognizerLanguage.LanguageTag); Emit '__END__'
} catch { Emit ('E' + "`t" + (B64 $_.Exception.Message)); Emit '__END__'; exit 2 }
while ($true) {
  $line = [Console]::In.ReadLine()
  if ($line -eq $null -or $line -eq '__quit__') { break }
  try {
    $path = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($line.Trim()))
    $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($path)) ([Windows.Storage.StorageFile])
    $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    try {
      $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
      $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
      $result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
      $n = 0
      foreach ($l in $result.Lines) { $n++; foreach ($w in $l.Words) { $r = $w.BoundingRect; Emit ('W' + "`t" + $n + "`t" + [int]$r.X + "`t" + [int]$r.Y + "`t" + [int]$r.Width + "`t" + [int]$r.Height + "`t" + (B64 $w.Text)) } }
    } finally { $stream.Dispose() }
  } catch { Emit ('E' + "`t" + (B64 $_.Exception.Message)) }
  Emit '__END__'
}
"""


def _ps_exe():
    if os.name != 'nt':
        return ''
    root = os.environ.get('SystemRoot', r'C:\Windows')
    exe = os.path.join(root, 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe')
    return exe if os.path.isfile(exe) else (shutil.which('powershell') or '')


def _b64d(v):
    try:
        return base64.b64decode(v.strip()).decode('utf-8', 'replace')
    except Exception:
        return v


class _Worker:
    """One long-running Windows PowerShell with the OCR engine loaded (≈0.2–0.5 s a page instead of a new
    PowerShell for every picture)."""

    def __init__(self, cmd=None):
        if cmd is None and os.environ.get('BM_OCR_WORKER_CMD'):  # tests: a stand-in that speaks the same protocol
            cmd = os.environ['BM_OCR_WORKER_CMD'].split('|')
        self.cmd, self.p, self.q, self.lock, self.lang, self.err = cmd, None, None, threading.Lock(), '', ''

    def alive(self):
        return self.p is not None and self.p.poll() is None

    def _pump(self, p, q):
        try:
            for raw in iter(p.stdout.readline, b''):
                q.put(raw.decode('utf-8', 'replace').rstrip('\r\n'))
        except Exception:
            pass
        q.put(None)

    def _read(self, timeout):
        out, end = [], time.time() + timeout
        while True:
            try:
                line = self.q.get(timeout=max(.05, end - time.time()))
            except queue.Empty:
                return None
            if line is None:
                return out or None
            if line == '__END__':
                return out
            out.append(line)

    def start(self, timeout=45):
        cmd = self.cmd
        if cmd is None:
            exe = _ps_exe()
            if not exe:
                self.err = 'Windows PowerShell not found'
                return False
            cmd = [exe, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-EncodedCommand', base64.b64encode(_PS.encode('utf-16-le')).decode('ascii')]
        try:
            self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                      creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except OSError as exc:
            self.err = 'Windows PowerShell could not start (' + type(exc).__name__ + ')'
            return False
        self.q = queue.Queue()
        threading.Thread(target=self._pump, args=(self.p, self.q), daemon=True, name='bm-winocr').start()
        lines = self._read(timeout)
        if lines and lines[0].startswith('READY'):
            self.lang = lines[0].split('\t', 1)[-1].strip()
            return True
        self.err = next((_b64d(x.split('\t', 1)[-1]) for x in (lines or []) if x.startswith('E\t')), '') or ('Windows OCR did not start' if lines is not None else 'Windows OCR did not answer in time')
        self.stop()
        return False

    def stop(self):
        p, self.p = self.p, None
        if p is not None:
            try:
                p.kill()
            except Exception:
                pass

    def ocr(self, path, timeout=90):
        with self.lock:
            if not self.alive() and not self.start():
                return None, self.err
            try:
                self.p.stdin.write((base64.b64encode(path.encode('utf-8')).decode('ascii') + '\n').encode('ascii'))
                self.p.stdin.flush()
            except Exception:
                self.stop()
                return None, 'Windows OCR stopped'
            lines = self._read(timeout)
            if lines is None:
                self.stop()
                return None, 'Windows OCR did not answer in time'
            errs = [_b64d(x.split('\t', 1)[-1]) for x in lines if x.startswith('E\t')]
            return [x for x in lines if x.startswith('W\t')], (errs[0] if errs else '')


_POOL = []
_POOL_LOCK = threading.Lock()


def _workers(n=2):
    with _POOL_LOCK:
        while len(_POOL) < n:
            _POOL.append(_Worker())
        return list(_POOL)


def _run_ocr(path):
    """Run one picture through the least busy worker (two pages can be read at the same time)."""
    ws = _workers()
    for w in ws:
        if w.alive() and not w.lock.locked():
            return w.ocr(path)
    for w in ws:
        if not w.lock.locked():
            return w.ocr(path)
    return ws[0].ocr(path)


def _registry_dirs(winreg=None):
    """Folders where an installer says Tesseract is: the UB Mannheim installer writes InstallDir under
    SOFTWARE\\Tesseract-OCR (HKLM or HKCU, 64- or 32-bit view); every installer, winget included, leaves an
    Uninstall entry; some add an App Paths entry. Windows only — an empty list anywhere else."""
    if winreg is None:
        if os.name != 'nt':
            return []
        try:
            import winreg  # noqa: F811
        except ImportError:
            return []
    out = []

    def add(v):
        # a folder (InstallDir), or a command line / icon that names an .exe in it:
        #   "C:\\Program Files\\Tesseract-OCR\\uninstall.exe" /S     C:\\...\\tesseract.exe,0
        v = os.path.expandvars(str(v or '').strip())
        if not v:
            return
        m = re.search(r'([A-Za-z]:\\[^"<>|*?\r\n]*?\.exe)', v, re.I)
        d = ntpath.dirname(m.group(1)) if m else v.strip('"').rstrip('\\')
        if d and d not in out:
            out.append(d)

    def values(root, path, names):
        try:
            with winreg.OpenKey(root, path) as k:
                for n in names:
                    try:
                        add(winreg.QueryValueEx(k, n)[0])
                    except OSError:
                        pass
        except OSError:
            pass

    roots = [getattr(winreg, 'HKEY_LOCAL_MACHINE', None), getattr(winreg, 'HKEY_CURRENT_USER', None)]
    for root in [r for r in roots if r is not None]:
        for path in ('SOFTWARE\\Tesseract-OCR', 'SOFTWARE\\WOW6432Node\\Tesseract-OCR'):
            values(root, path, ('InstallDir', 'Path', 'InstallLocation'))
        values(root, 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\tesseract.exe', ('', 'Path'))
        for base in ('SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall', 'SOFTWARE\\WOW6432Node\\Microsoft\\Windows\\CurrentVersion\\Uninstall'):
            try:
                with winreg.OpenKey(root, base) as k:
                    i = 0
                    while i < 4000:
                        try:
                            sub = winreg.EnumKey(k, i)
                        except OSError:
                            break
                        i += 1
                        try:
                            with winreg.OpenKey(k, sub) as sk:
                                try:
                                    name = str(winreg.QueryValueEx(sk, 'DisplayName')[0])
                                except OSError:
                                    name = sub
                                if 'tesseract' not in (name + ' ' + sub).lower():
                                    continue
                                for n in ('InstallLocation', 'DisplayIcon', 'UninstallString'):
                                    try:
                                        add(winreg.QueryValueEx(sk, n)[0])
                                    except OSError:
                                        pass
                        except OSError:
                            pass
            except OSError:
                pass
    return out


def _candidate_paths():
    """Every place Tesseract is usually found on a Windows PC, most likely first."""
    env = os.environ.get('TESSERACT_CMD', '').strip().strip('"')
    out = [env if env.lower().endswith('.exe') or not env else os.path.join(env, 'tesseract.exe')]
    out += [os.path.join(d, 'tesseract.exe') for d in _registry_dirs()]
    out += TESSERACT_PATHS[1:]
    home = os.path.expanduser('~')
    out += [os.path.join(home, c, 'Library', 'bin', 'tesseract.exe') for c in ('anaconda3', 'miniconda3', 'Anaconda3', 'Miniconda3')]
    if os.name == 'nt':
        for drive in 'CDEFGH':
            for sub in ('Tesseract-OCR', os.path.join('Program Files', 'Tesseract-OCR'), os.path.join('Program Files (x86)', 'Tesseract-OCR'),
                        os.path.join('Tools', 'Tesseract-OCR'), os.path.join('OCR', 'Tesseract-OCR')):
                out.append(f'{drive}:\\{sub}\\tesseract.exe')
        try:
            import glob
            wg = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Microsoft', 'WinGet', 'Packages')
            out += sorted(glob.glob(os.path.join(wg, 'UB-Mannheim.TesseractOCR*', 'tesseract.exe')) + glob.glob(os.path.join(wg, 'UB-Mannheim.TesseractOCR*', '*', 'tesseract.exe')))
        except Exception:
            pass
    seen, uniq = set(), []
    for c in out:
        k = os.path.normcase(c) if c else ''
        if c and k not in seen:
            seen.add(k)
            uniq.append(c)
    return uniq


def _tesseract_path():
    """Tesseract already on this PC — PATH, TESSERACT_CMD, the installer's registry entries or the usual folders.
    When it is found it is used as it is: nothing is downloaded."""
    # 1C58: a program named in TESSERACT_CMD comes first (the cloud host's own copy, vercel_ocr/tesseract)
    env = os.environ.get('TESSERACT_CMD', '').strip().strip('"')
    if env and os.path.isfile(env) and os.access(env, os.X_OK):
        return env
    exe = shutil.which('tesseract')
    if exe:
        return exe
    for c in _candidate_paths():
        try:
            if os.path.isfile(c):
                return c
        except (OSError, ValueError):
            continue
    return ''


def status(refresh=False):
    """{'engine': 'tesseract' | 'windows' | 'none', 'detail': ..., 'version': ...} — checked once per server run."""
    with _LOCK:
        if _STATE['checked'] and not refresh:
            return dict(_STATE)
        _STATE.update({'checked': True, 'engine': 'none', 'detail': '', 'version': ''})
        exe = _tesseract_path()
        if exe:
            try:
                import pytesseract  # noqa: F401
                if not getattr(pytesseract, '_bm_windows_ocr', False):
                    pytesseract.pytesseract.tesseract_cmd = exe
                    try:
                        _STATE['version'] = str(pytesseract.get_tesseract_version())
                    except Exception:
                        _STATE['version'] = ''
                    _STATE.update({'engine': 'tesseract', 'detail': exe})
                    os.environ.setdefault('TESSERACT_CMD', exe)
                    return dict(_STATE)
            except ImportError:
                _STATE['detail'] = 'Tesseract found but the pytesseract package is missing'
        if os.name == 'nt' or os.environ.get('BM_OCR_WORKER_CMD'):
            w = _workers()[0]
            ok = w.alive() or w.start()
            if ok:
                _STATE.update({'engine': 'windows', 'detail': 'Windows built-in OCR', 'version': w.lang})
                return dict(_STATE)
            _STATE['detail'] = (_STATE['detail'] + '; ' if _STATE['detail'] else '') + 'Windows OCR: ' + (w.err or 'unavailable')
        else:
            _STATE['detail'] = _STATE['detail'] or 'Tesseract is not installed'
        return dict(_STATE)


def message():
    s = status()
    t = s.get('selftest') or {}
    if s['engine'] == 'tesseract' and t and not t.get('ok'):
        return ('Tesseract was found (' + (s['detail'] or 'tesseract.exe') + ') but could not read the test picture (' + (t.get('detail') or 'no text') +
                '). It is not downloaded again: reinstall Tesseract OCR with the English language, or set TESSERACT_CMD to the right tesseract.exe.')
    if s['engine'] != 'none' and t and not t.get('ok'):
        return ('Windows OCR was found but could not read the test picture (' + (t.get('detail') or 'no text') +
                '). Run START_HERE_WINDOWS.bat again: it installs Tesseract OCR once, only when no Tesseract is on this PC.')
    if s['engine'] == 'tesseract':
        return 'Pictures and scanned pages are read with Tesseract' + (f" {s['version']}" if s['version'] else '')
    if s['engine'] == 'windows' and t.get('fallbackFrom') == 'tesseract':
        return ('Pictures and scanned pages are read with Windows built-in OCR' + (f" ({s['version']})" if s['version'] else '') +
                ': the installed Tesseract could not read the test picture, so Windows OCR is used instead.')
    if s['engine'] == 'windows':
        return 'Pictures and scanned pages are read with Windows built-in OCR' + (f" ({s['version']})" if s['version'] else '')
    return ('Pictures and scanned pages cannot be read on this computer: no OCR engine was found (' + (s['detail'] or 'Tesseract not installed') +
            '). Close the server window and run START_HERE_WINDOWS.bat again - it installs Tesseract OCR automatically '
            '(or: winget install UB-Mannheim.TesseractOCR).')


def _test_image():
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new('RGB', (980, 240), 'white')
    d = ImageDraw.Draw(img)
    font = None
    for name in ('arial.ttf', 'Arial.ttf', 'segoeui.ttf', 'DejaVuSans.ttf', 'LiberationSans-Regular.ttf'):
        try:
            font = ImageFont.truetype(name, 58)
            break
        except Exception:
            continue
    if font is None:
        try:
            font = ImageFont.load_default(size=58)
        except TypeError:
            font = ImageFont.load_default()
    d.text((34, 30), 'INVOICE 450.00', fill='black', font=font)
    d.text((34, 130), 'THC 1,250.50', fill='black', font=font)
    return img


def _try_engine(engine):
    """Read the generated test picture with one engine: {'ok', 'engine', 'text', 'ms', 'detail'}."""
    res = {'ok': False, 'engine': engine, 'text': '', 'ms': 0, 'detail': ''}
    t0 = time.time()
    try:
        img = _test_image()
        if engine == 'windows':
            text = windows_text(img)
        else:
            import pytesseract
            text = pytesseract.image_to_string(img)
        res['text'] = ' '.join(str(text).split())[:80]
        digits = res['text'].replace(',', '').replace(' ', '')
        res['ok'] = '450' in digits or '1250' in digits
        if not res['ok']:
            res['detail'] = 'the engine answered but did not read the test numbers' + (f" (got: {res['text'][:40]})" if res['text'] else '')
    except Exception as exc:
        res['detail'] = f'{type(exc).__name__}: {exc}'[:200]
    res['ms'] = int((time.time() - t0) * 1000)
    return res


def selftest(refresh=False):
    """Read a generated picture with the engine in use: proves OCR really works on this PC (not only that it exists).
    V1C: when Tesseract is installed but cannot read (for example its language data is missing), Windows' own OCR
    takes over on Windows 10 / 11, so pictures are still read; the message names both."""
    s = status(refresh)
    if s.get('selftest') and not refresh:
        return s['selftest']
    if s['engine'] == 'none':
        res = {'ok': False, 'engine': 'none', 'text': '', 'ms': 0, 'detail': s['detail'] or 'no OCR engine'}
    else:
        res = _try_engine(s['engine'])
    if not res['ok'] and s['engine'] == 'tesseract' and (os.name == 'nt' or os.environ.get('BM_OCR_WORKER_CMD')):
        w = _workers()[0]
        if w.alive() or w.start():
            res2 = _try_engine('windows')
            if res2['ok']:
                with _LOCK:
                    _STATE.update({'engine': 'windows', 'version': w.lang,
                                   'detail': 'Windows built-in OCR (Tesseract at ' + (s['detail'] or 'tesseract.exe') + ' could not read: ' + (res['detail'] or 'no text')[:90] + ')'})
                install_fallback()
                res2['fallbackFrom'] = 'tesseract'
                res = res2
    with _LOCK:
        _STATE['selftest'] = res
    return res


def windows_words(image):
    """[(x, y, w, h, text, line_no)] in image pixels, or [] (results remembered by picture content)."""
    from PIL import Image
    img = image if isinstance(image, Image.Image) else Image.open(image)
    if img.mode not in ('RGB', 'L'):
        img = img.convert('RGB')
    scale = 1.0
    if max(img.size) > 9800:  # Windows OCR limit (OcrEngine.MaxImageDimension = 10000)
        scale = 9800.0 / max(img.size)
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))))
    key = hashlib.md5(img.tobytes()).hexdigest() + str(img.size)
    with _LOCK:
        if key in _WIN_CACHE:
            return _WIN_CACHE[key]
    fd, tmp = tempfile.mkstemp(prefix='bm_ocr_', suffix='.png')
    os.close(fd)
    try:
        img.save(tmp, 'PNG')
        lines, err = _run_ocr(os.path.abspath(tmp))
        out = '\n'.join(lines or [])
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass
    words = []
    for line in (out or '').splitlines():
        parts = line.split('\t')
        if len(parts) >= 7 and parts[0] == 'W':
            try:
                ln, x, y, w, h = (int(float(v)) for v in parts[1:6])
            except ValueError:
                continue
            text = _b64d('\t'.join(parts[6:])).strip()
            if text:
                k = 1.0 / scale
                words.append((int(x * k), int(y * k), int(w * k), int(h * k), text, ln))
    if err and not words:
        return words  # a failed read is not remembered: the next try may work (worker restarted)
    with _LOCK:
        if len(_WIN_CACHE) > 64:
            _WIN_CACHE.clear()
        _WIN_CACHE[key] = words
    return words


def rows_from_words(words):
    """Group word boxes into printed rows (same height band), left to right."""
    if not words:
        return []
    ws = sorted(words, key=lambda w: (w[1] + w[3] / 2.0, w[0]))
    rows = []
    for w in ws:
        cy, h = w[1] + w[3] / 2.0, max(1, w[3])
        for r in rows:
            if abs(r['cy'] - cy) <= max(r['h'], h) * 0.55:
                r['w'].append(w)
                r['cy'] = (r['cy'] * (len(r['w']) - 1) + cy) / len(r['w'])
                r['h'] = max(r['h'], h)
                break
        else:
            rows.append({'cy': cy, 'h': h, 'w': [w]})
    rows.sort(key=lambda r: r['cy'])
    return [sorted(r['w'], key=lambda w: w[0]) for r in rows]


def windows_text(image, config=''):
    words = windows_words(image)
    if not words:
        return ''
    if '--psm 11' in config or '--psm 12' in config:
        by_line = {}
        for w in words:
            by_line.setdefault(w[5], []).append(w)
        return '\n'.join(' '.join(x[4] for x in sorted(v, key=lambda w: w[0])) for _, v in sorted(by_line.items())) + '\n'
    return '\n'.join(' '.join(w[4] for w in row) for row in rows_from_words(words)) + '\n'


def windows_data(image):
    words = windows_words(image)
    d = {k: [] for k in ('level', 'page_num', 'block_num', 'par_num', 'line_num', 'word_num', 'left', 'top', 'width', 'height', 'conf', 'text')}
    for i, (x, y, w, h, t, ln) in enumerate(words):
        for k, v in (('level', 5), ('page_num', 1), ('block_num', 1), ('par_num', 1), ('line_num', ln), ('word_num', i + 1),
                     ('left', x), ('top', y), ('width', w), ('height', h), ('conf', 90), ('text', t)):
            d[k].append(v)
    return d


def install_fallback():
    """If Tesseract is unavailable but Windows OCR works, answer ``pytesseract`` calls with Windows OCR."""
    s = status()
    if s['engine'] != 'windows':
        return False
    real = sys.modules.get('pytesseract')
    mod = types.ModuleType('pytesseract')
    mod._bm_windows_ocr = True

    class Output:
        STRING, BYTES, DICT, DATAFRAME = 'string', 'bytes', 'dict', 'data.frame'

    class TesseractNotFoundError(EnvironmentError):
        pass

    def image_to_string(image, lang=None, config='', nice=0, output_type=Output.STRING, timeout=0):
        return windows_text(image, config or '')

    def image_to_data(image, lang=None, config='', nice=0, output_type=Output.STRING, timeout=0, pandas_config=None):
        d = windows_data(image)
        if output_type == Output.DICT:
            return d
        head = '\t'.join(d.keys())
        lines = ['\t'.join(str(d[k][i]) for k in d) for i in range(len(d['text']))]
        return '\n'.join([head] + lines)

    mod.Output = Output
    mod.TesseractNotFoundError = TesseractNotFoundError
    mod.TesseractError = RuntimeError
    mod.image_to_string = image_to_string
    mod.image_to_data = image_to_data
    mod.get_tesseract_version = lambda: 'Windows OCR'
    mod.pytesseract = types.SimpleNamespace(tesseract_cmd='windows-ocr', Output=Output)
    if real is not None:
        mod._real = real
    sys.modules['pytesseract'] = mod
    return True


if __name__ == '__main__':
    # START_HERE_WINDOWS.bat:  python ocr_engine.py --selftest   (exit code 0 = OCR works on this PC)
    if '--selftest' in sys.argv:
        r = selftest(refresh=True)
        st = status()
        name = {'tesseract': 'Tesseract', 'windows': 'Windows built-in OCR', 'none': 'none'}.get(st['engine'], st['engine'])
        if r['ok']:
            where = f" ({st['detail']})" if st['engine'] == 'tesseract' and st.get('detail') else ''
            print(f"OCR ready: {name}{(' ' + st['version']) if st['version'] else ''}{where} - test picture read in {r['ms'] / 1000:.1f} s".encode('ascii', 'replace').decode('ascii'))
            if r.get('fallbackFrom') == 'tesseract':
                print('  (Tesseract is installed but could not read the test picture - Windows OCR is used instead)')
        else:
            print('OCR not ready: ' + (r['detail'] or st['detail'] or 'no OCR engine').encode('ascii', 'replace').decode('ascii'))
        for w in _POOL:
            w.stop()
        sys.exit(0 if r['ok'] else 1)
    # START_HERE_WINDOWS.bat:  python ocr_engine.py --find   (exit code 0 = Tesseract is already installed: never download it)
    if '--find' in sys.argv:
        exe = _tesseract_path()
        print(('Tesseract found: ' + exe) if exe else 'Tesseract not found on this PC')
        sys.exit(0 if exe else 1)
