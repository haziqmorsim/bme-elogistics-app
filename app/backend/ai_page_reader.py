"""1C57 · Claude reads a scanned invoice page — once.

Why: on the cloud host (Vercel Hobby, one CPU) the full Tesseract reading of a scanned page takes about 12 CPU seconds
(14 pages ≈ 3 minutes, and the month's CPU allowance is about 1 300 pages). Claude reads a page in a few seconds while
the server only waits, and several pages are read at the same time.

1C57c — one reading per page, no going back and forth:
  * The quick model (Haiku, BM_AI_OCR_MODEL) reads every page once. Claude is asked for a faithful transcription —
    every printed line on its own line, table columns kept apart, "?" for a character it cannot read — and the same
    invoice readers as for a Tesseract reading work on that text (supplier, invoice number, dates, fee rows, codes,
    the table total check).
  * The reading is used at once when it checks out by itself (sure()): an invoice number (in the supplier's own format
    when that is known), a date, an amount on every row, the rows adding up to the printed total, nothing unreadable.
  * Only a page that does not (blurred, unreadable figures, rows not adding up) is read once by the stronger model
    (Sonnet, BM_AI_OCR_MODEL2; "off" skips it); the better of the two readings is kept and what is still unsure is
    marked for checking on the PDF. Tesseract does not read a page Claude has read.
  * Tesseract reads a page only when Claude is not used: not set up, the month's allowance used
    (BM_AI_OCR_PAGES_MONTH, 1 000 pages by default — counted once per page, whichever model read it), or Claude did
    not answer (busy / error — the reason is shown on the page). BM_AI_PAGE_READ=0 turns Claude reading off.
"""
import base64
import datetime
import io
import os
import re
import threading
import time

import pdf_turn

TIME_LIMIT = 45            # seconds for one page (the quick model). 1D38: 60 and 90 before: a page nobody answers for goes on sooner
TIME_LIMIT_2 = 70          # the stronger model writes more slowly
PAUSE_SECONDS = 60
WAIT_LIMIT = 45            # seconds one page may wait for a busy AI service
_PROMPT = """Transcribe this scanned page exactly as printed, as plain text; then, for an invoice, list its main figures.

PART 1 — the page
- One printed line per output line, top to bottom, left to right. Keep the words of one line on that line; text printed
  side by side in two columns stays on one line, the columns apart by at least three spaces.
- In tables keep each row on one line and separate the columns with at least three spaces, in the printed order. An empty
  cell between two filled ones is written as "-". Do not leave out a row, not even one with an amount of 0.00.
- Copy every number, code, date and amount character by character exactly as printed (keep commas, dots, "RM", "USD");
  never correct, round, convert or add anything. In invoice numbers look twice at characters that resemble each other:
  0 O D, 1 I l 7, 2 Z, 5 S, 6 G, 8 B 3, and at every dash and slash.
- A figure with a stamp, a tick or a pen line over it is read when its print can be made out. If a character is
  unreadable (blurred, cut off, covered) write ? in its place — never guess a digit.
- Copy handwriting and stamps only when clearly readable, on lines of their own, never inside a printed line.
- Do not describe the page, do not use markdown, do not add any notes.

PART 2 — only when the page is an invoice, a bill, a debit note or a credit note. After the last line of the page write
=== SUMMARY
and then these lines, each value read again from the page and copied as printed ("-" when it is not printed on this page):
Issued by: the company that issues the invoice (the letterhead), never the customer
Invoice number: the issuer's own number of this invoice — not a PO, D/O, job, booking, account, customer or registration number
Invoice date: the date of the invoice — not the due date, a delivery or a stamp's date
Charge: description | quantity | unit | unit price | amount before tax | tax amount | amount with tax
(one "Charge:" line for each charge of the table, in the printed order, no totals; ringgit and sen printed in two columns
are one amount: 1,515.20; amounts printed in two columns, taxable and non-taxable, are one kind of amount: take the one
the row has; a quantity and a price for each container size on one row is one line for each size, with the size after the
description. Words printed on a second line belong to the description above them; a container, seal, D/O or lorry number
under a charge does not, and a heading over a group of charges is no charge)
Discount: the discount taken off the total
Total before tax: the total of all the charges before tax (taxable and non-taxable together)
Tax: the total tax (SST)
Total: the total amount payable

Output only the transcription and, for an invoice, the summary."""

_LOCK = threading.Lock()
_STATE = {'table': False}
TOOK = []                      # 1D11: seconds of each question to Claude in this program (one page's worker)
LAST = threading.local()       # LAST.why: why the last call gave no reading (shown on the page that Tesseract read)


def _setting(name, default=''):
    """An environment variable (cloud host), else the line in .env.ai / .env (PC)."""
    v = os.environ.get(name)
    if v is None:
        try:
            import ai_agent
            v = ai_agent._file_value(name)
        except Exception:  # noqa: BLE001
            v = ''
    return str(v or default).strip()


def _limit():
    try:
        return max(0, int(_setting('BM_AI_OCR_PAGES_MONTH', '1000')))
    except ValueError:
        return 1000


def enabled():
    if _setting('BM_AI_PAGE_READ', '1') == '0' or _limit() == 0:
        return False
    try:
        import ai_agent
        return ai_agent.provider() == 'claude' and ai_agent.configured()
    except Exception:  # noqa: BLE001
        return False


def _month():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m')


def take_page(again=True):
    """One page from this month's allowance (counted in the database, shared by every server); False when used up."""
    try:
        import db_backend as db
        with db.connect(timeout=10) as c:
            if not _STATE['table']:
                c.execute('CREATE TABLE IF NOT EXISTS bm_ai_ocr_usage (month TEXT PRIMARY KEY, pages INTEGER NOT NULL)')
                _STATE['table'] = True
            row = c.execute('INSERT INTO bm_ai_ocr_usage(month,pages) VALUES(?,1) ON CONFLICT(month) DO UPDATE '
                            'SET pages=bm_ai_ocr_usage.pages+1 RETURNING pages', (_month(),)).fetchone()
            c.commit()
        return bool(row) and int(row[0]) <= _limit()
    except Exception:  # noqa: BLE001 — no counter, no Claude reading (never an unlimited bill)
        if again:                                # 1D10: the database busy for a moment does not cost the page its good reading
            time.sleep(.6)
            return take_page(False)
        return False


def give_back():
    """1C99: Claude did not read the page (used up, refused, busy, no line) — it does not count against the month."""
    try:
        import db_backend as db
        with db.connect(timeout=10) as c:
            c.execute('UPDATE bm_ai_ocr_usage SET pages=pages-1 WHERE month=? AND pages>0', (_month(),))
            c.commit()
    except Exception:  # noqa: BLE001
        pass


def used_this_month():
    try:
        import db_backend as db
        with db.connect(timeout=10) as c:
            row = c.execute('SELECT pages FROM bm_ai_ocr_usage WHERE month=?', (_month(),)).fetchone()
        return int(row[0]) if row else 0
    except Exception:  # noqa: BLE001
        return 0


def fit_size(w, h, longest=2576, patches=4784):
    """The largest size of a w x h picture the model sees without making it smaller itself (its picture is cut into squares of
    28 pixels, at most `patches` of them): 1D03 — small print on a page sent at 1 800 pixels was read a size smaller."""
    f = longest / float(max(w, h))
    for _ in range(60):
        a, b = max(1, int(w * f)), max(1, int(h * f))
        if -(-a // 28) * -(-b // 28) <= patches:
            return a, b
        f *= .99
    return a, b


def encode(img, most=1.6):
    """A picture for the AI service as base64: grey unless there is coloured ink on the page (a stamp is told from the print under
    it by its colour), without loss when that stays small, else JPEG at a quality that keeps the letters. Small pictures are
    enlarged up to `most` times: the model sees squares of 28 pixels, and two small letters in one square are easily mixed up."""
    from PIL import Image, ImageOps
    try:
        import page_ocr
        colour = page_ocr.coloured(img)
    except Exception:  # noqa: BLE001
        colour = False
    if not colour:
        img = ImageOps.grayscale(img)
    size = fit_size(img.width, img.height)
    if size[0] > most * img.width:                                # a small picture gains nothing from being made ten times larger
        size = (int(most * img.width), int(most * img.height))
    if img.size != size and (img.width > size[0] or img.width < .97 * size[0]):
        img = img.resize(size, Image.LANCZOS)
    buf = io.BytesIO()
    if not colour:
        img.save(buf, format='PNG', compress_level=3)                    # 1D44: the same picture, packed in half the time …
        if buf.tell() > 2_600_000:                                      # … and packed tighter only when it is large
            buf = io.BytesIO()
            img.save(buf, format='PNG', compress_level=6)
    if colour or buf.tell() > 2_600_000:
        buf = io.BytesIO()
        img.save(buf, format='JPEG', quality=92, subsampling=0)
    return base64.b64encode(buf.getvalue()).decode()


def media_type(data):
    """image/jpeg or image/png, by the first bytes of the base64 text."""
    return 'image/jpeg' if str(data or '').startswith('/9j/') else 'image/png'


def _png(page, longest=1800):
    import page_image
    return encode(page_image.raster(page))


def model(tier=1):
    """tier 1: the quick model (Haiku) reads every page; tier 2: the stronger model (Sonnet) reads only a page the quick
    one could not prove (BM_AI_OCR_MODEL / BM_AI_OCR_MODEL2; BM_AI_OCR_MODEL2=off skips the second reading)."""
    import ai_agent
    if tier == 1 and _setting('BM_AI_OCR_FORCE2') == '1':
        # 1C85 (5): a page read again because its invoice did not add up — the stronger model reads it (no second look)
        v = _setting('BM_AI_OCR_MODEL2', 'claude-sonnet-5-6')
        if v and v.lower() not in ('0', 'off', 'none', 'no'):
            return v
    if tier == 2:
        v = _setting('BM_AI_OCR_MODEL2', 'claude-sonnet-5-6')
        return '' if v.lower() in ('0', 'off', 'none', 'no') or v == model(1) else v
    return _setting('BM_AI_OCR_MODEL') or ai_agent.fast_model() or ai_agent.model()


def _pause_file():
    import tempfile
    return os.path.join(tempfile.gettempdir(), 'bm_ai_ocr_pause')


def _pause(retry_after=None):
    """The AI service said 'too many' — every page worker on this computer / server skips Claude for a while."""
    try:
        wait = max(20, min(600, int(float(retry_after or PAUSE_SECONDS))))
    except ValueError:
        wait = PAUSE_SECONDS
    try:
        with open(_pause_file(), 'w') as f:
            f.write(str(time.time() + wait))
    except OSError:
        pass


def _paused():
    try:                                               # 1C99: used up / key refused — known from any other question
        import ai_agent
        if ai_agent.paused():
            return True
    except Exception:  # noqa: BLE001
        pass
    try:
        with open(_pause_file()) as f:
            return time.time() < float(f.read().strip() or 0)
    except (OSError, ValueError):
        return False


def prepare(page):
    """The page picture for Claude (made in the calling thread — PyMuPDF pages are not shared between threads), or
    None when Claude does not read this page (not set up, or the AI service was busy a moment ago)."""
    if not enabled() or _paused() or used_this_month() >= _limit():
        return None
    try:
        return _png(page)
    except Exception:  # noqa: BLE001
        return None


# ── readings kept on this computer / server: the same page scanned again costs no tokens ───────────────────────────
_PROMPT_VERSION = '1D62'


def _cache_dir():
    import tempfile
    d = _setting('BM_AI_OCR_CACHE') or os.path.join(tempfile.gettempdir(), 'bm_ai_ocr_cache')
    return '' if d.lower() in ('0', 'off') else d


def _cache_path(png, tier):
    import hashlib
    d = _cache_dir()
    if not d:
        return ''
    h = hashlib.sha256(('%s|%s|' % (_PROMPT_VERSION, model(tier))).encode() + png.encode()).hexdigest()[:40]
    return os.path.join(d, h + '.txt')


def _cached(png, tier):
    p = _cache_path(png, tier)
    try:
        with open(p, encoding='utf-8') as f:
            return f.read()
    except (OSError, ValueError):
        return None


def _keep(png, tier, text):
    p = _cache_path(png, tier)
    if not p:
        return
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + '.tmp%d' % os.getpid(), 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(p + '.tmp%d' % os.getpid(), p)
        names = sorted(os.listdir(os.path.dirname(p)))
        if len(names) > 3000:     # the oldest readings go (a few MB at most)
            olds = sorted(names, key=lambda n: os.path.getmtime(os.path.join(os.path.dirname(p), n)))[:500]
            for n in olds:
                try:
                    os.remove(os.path.join(os.path.dirname(p), n))
                except OSError:
                    pass
    except OSError:
        pass


def _why(text):
    LAST.why = text
    return None


_SUMMARY = re.compile(r'(?im)^\W*={2,}\s*SUMMARY\b.*$|^\W*\**\s*PART\s*2\b.*$')
_FIELD = re.compile(r'(?i)^\W*(issued\s+by|supplier|invoice\s+(?:number|no\.?)|invoice\s+date|charge|discount|total\s+before\s+tax|tax|total)\s*\**\s*:\s*(.*)$')


def split(answer):
    """1D03: (the page's text, what the summary under it says) — {} without a summary. {'supplier','no','date','rows':[…],'net','tax',
    'total','disc'}; a value that is not printed is ''."""
    t = str(answer or '')
    t = re.sub(r'(?im)^\W*\**\s*PART\s*1\b.*\n', '', t, count=1)
    m = None
    for m in _SUMMARY.finditer(t):
        pass
    if m is None:
        return t, {}
    page, tail = t[:m.start()].rstrip(), t[m.end():]
    out = {'supplier': '', 'no': '', 'date': '', 'rows': [], 'net': '', 'tax': '', 'total': '', 'disc': ''}
    name = {'issued by': 'supplier', 'supplier': 'supplier', 'invoice number': 'no', 'invoice no': 'no', 'invoice no.': 'no', 'invoice date': 'date', 'discount': 'disc', 'total before tax': 'net', 'tax': 'tax', 'total': 'total'}
    seen = False
    for ln in tail.splitlines():
        f = _FIELD.match(ln)
        if not f:
            continue
        seen = True
        k, v = re.sub(r'\s+', ' ', f.group(1).lower()), f.group(2).strip().strip('*').strip()
        v = '' if re.fullmatch(r'[-–—\s]*|n/?a|none|not printed', v, re.I) else v
        if k == 'charge':
            p = [x.strip() for x in v.split('|')]
            if len(p) >= 2 and p[0]:
                p += [''] * (7 - len(p))
                out['rows'].append(['' if re.fullmatch(r'[-–—]*|n/?a', x, re.I) else x for x in p[:7]])
        elif v and not out[name[k]]:
            out[name[k]] = v
    return (page, out) if seen else (t[:m.start()].rstrip() + '\n' + tail, {})


def transcribe(png, tier=1):
    """The page as text ('' for a blank page), or None (LAST.why says why: busy, error, no answer in time, the month's
    pages used)."""
    LAST.why = ''
    LAST.fields = {}
    LAST.ended = True
    if not png or not model(tier):
        return _why('no model')
    kept = _cached(png, tier)
    if kept is not None and not about_the_page(kept):     # 1C90: a sentence kept by an older version is not a reading
        kept, LAST.fields = split(kept)
        LAST.ended = bool(LAST.fields) or not kept.strip()
        return kept
    if _paused():
        return _why('Claude is not available right now — the system reads the page')
    # the month's allowance counts pages: the quick model's reading of a page (Sonnet's second look is not counted)
    if tier == 1 and not take_page():
        return _why("this month's %d Claude pages are used — Tesseract reads the rest" % _limit())
    text = _ask(png, tier)
    if text is not None:
        _keep(png, tier, text)
        text, LAST.fields = split(text)
        LAST.ended = bool(LAST.fields) or not text.strip()       # the list comes last: without it the copy may have stopped half way down the page
    elif tier == 1 and re.match(r'HTTP|network|the AI service', str(LAST.why or '')):
        give_back()
    return text


def _ask(png, tier):
    import ai_agent
    # 1C94: room for the thinking a newer model always does first (Claude Sonnet 5.6) as well as the reading. 1D03: for the
    # quick model too — it thinks as well, and a long table was cut off after 4 000 tokens with nobody noticing
    # 1D11: copying a page needs little thinking; at the usual effort the quick model thought for longer than it wrote
    body = {'model': model(tier), 'max_tokens': 16000, 'output_config': {'effort': 'low'},
            'messages': [{'role': 'user', 'content': [
                {'type': 'image', 'source': {'type': 'base64', 'media_type': media_type(png), 'data': png}},
                {'type': 'text', 'text': _PROMPT}]}]}
    # a refused request (429 / 529: the service is busy, or a new account is asked to ramp up slowly) costs nothing:
    # wait as the service asks and try again (45 s of waiting at most per page); only after that this page goes to
    # Tesseract — and every other page for the next minute (_pause), so the pages do not all wait in turn
    waited = 0.0
    for attempt in range(1, 6):
        if _paused():
            return _why('the AI service was busy a moment ago')
        try:
            import requests
            began = time.time()
            with pdf_turn.away():
                r = requests.post(os.environ.get('BM_AI_API_URL') or ai_agent.API_URL, json=body,
                                  timeout=(10, TIME_LIMIT if tier == 1 else TIME_LIMIT_2), headers=ai_agent.headers())
        except Exception as e:  # noqa: BLE001 — network / timeout
            return _why('no answer in time' if 'imeout' in type(e).__name__ else 'network: ' + type(e).__name__)
        TOOK.append(round(time.time() - began, 1))
        if r.status_code == 400 and 'output_config' in body and re.search(r'effort|output_config', r.text or ''):
            body.pop('output_config')                                  # an older model set in the settings does not know it
            continue
        if r.status_code in (429, 529):
            try:
                wait = float(r.headers.get('retry-after') or 0) or 5.0
            except ValueError:
                wait = 5.0
            if attempt < 5 and waited + wait <= WAIT_LIMIT:
                with pdf_turn.away():
                    time.sleep(wait)
                waited += wait
                continue
            _pause(60)
            return _why('the AI service is busy (HTTP %d)' % r.status_code)
        if r.status_code != 200:
            try:
                msg = ((r.json() or {}).get('error') or {}).get('message') or ''
            except ValueError:
                msg = ''
            if r.status_code in (401, 402) or (r.status_code in (400, 403) and ai_agent._USED_UP.search(msg) and 'model' not in msg.lower()):
                exc = ai_agent.AIUnavailable('The Claude credit is used up (%s): %s' % (r.status_code, msg[:200]) if r.status_code != 401
                                             else 'The AI key was refused (401). Check ANTHROPIC_API_KEY.', r.status_code)
                ai_agent._pause(ai_agent._PAUSE_LONG, exc)     # 1C99: the other pages, and Ask AI, do not ask again for a while
                _pause(ai_agent._PAUSE_LONG)
            return _why(('HTTP %d %s' % (r.status_code, msg)).strip()[:160])
        try:
            res = r.json()
        except ValueError:
            return _why('unreadable answer')
        try:
            import ai_usage
            ai_usage.note(body.get('model'), res.get('usage'), 'page_read_tier%d' % tier)
        except Exception:  # noqa: BLE001
            pass
        if res.get('stop_reason') in ('max_tokens', 'refusal', 'model_context_window_exceeded'):
            # 1D03: the last lines (the total!) are missing: such a reading looked right because nothing contradicted it
            return _why('the reading was cut off' if res.get('stop_reason') != 'refusal' else 'the AI service did not read this page')
        text = ''.join(b.get('text') or '' for b in res.get('content') or [] if b.get('type') == 'text')
        text = re.sub(r'^```[a-z]*\n|\n```\s*$', '', text.strip())
        text = re.sub(r'(?i)^here (?:is|are) the (?:full |exact )?transcription[^\n]*\n+', '', text)
        # 1C90: an answer about the page instead of the page ("I can't read this image", "This page shows …") is no
        # reading: Tesseract reads that page. Before, a short one passed as a blank page and a longer one as a page that
        # is not an invoice — an invoice on it was left out without a word.
        if about_the_page(text):
            return _why("the answer was not the page's text")
        return text if len(text.strip()) >= 30 else ''     # a blank page (or nothing readable on it): '' — not asked again
    return _why('the AI service is busy')


_ABOUT = re.compile(r"(?is)^\W*(?:i(?:'m|\u2019m| am| can| cannot| can't| can\u2019t| could| couldn't| don't| do not| was| have| will| see| read| apologi[sz]e| need| would)\b"
                    r"|sorry\b|unfortunately\b|as an ai\b"
                    r"|(?:this|the) (?:page|image|picture|document|scan|photo) (?:is(?!\s+intentionally)|shows|appears|contains|seems|does|has|was|looks|cannot|can't|only)\b"
                    r"|there is no (?:text|readable)|no (?:text|readable text) (?:is|was|found|visible))")


def about_the_page(text):
    """1C90: True when the answer talks about the page (a refusal, an apology, a description) instead of copying it:
    a sentence or two that starts the way a person speaks. A real page — even one starting "I" — has its printed lines."""
    t = str(text or '').strip()
    first = t.split('\n', 1)[0]
    if not re.search(r'[a-z]', first):          # a printed heading in capitals ("I-LOGISTICS SDN BHD") — a page
        return False
    return bool(_ABOUT.match(t)) and (len(t) < 400 or t.count('\n') < 3)


# ── is a reading sure by itself? (1C57c — no second reading by Tesseract) ────────────────────────────────────────
_UNREADABLE = re.compile(r'\d\?|\?\d|\d[.,]\?')
class _TotalLine:
    """Does the page print a total? "GRAND TOTAL 1,060.00" — and (1D03) in the other ways a total is written: "Amount Due 250",
    "Jumlah Besar 270.00", ringgit and sen in two columns."""
    rx = re.compile(r'(?im)^(?:.*\b(?:GRAND\s+|NET\s+|SUB\s*)?TOTAL\b|\W*JUMLAH(?:\s+(?:BESAR|KESELURUHAN|PERLU\s+DIBAYAR))?\b\W*(?:\(?(?:RM|MYR)\)?)?).*\d[\d,]*\.\d{2}')

    def search(self, text):
        m = self.rx.search(text)
        if m:
            return m
        try:
            import invoice_layout as L
            import page_cells
            for r in page_cells.from_text(text):
                lab = re.split(r'\s(?=(?:RM|MYR)?\s?[\d(])', re.sub(r'(?:@\s*)?\d+(?:\.\d+)?\s*%', ' ', r.text))[0]
                if L.kind_of_total(lab.strip(' :')) in ('net', 'nett', 'total', 'gross') and L._figs(r.cells):
                    return r
        except Exception:  # noqa: BLE001
            pass
        return None


_TOTAL_LINE = _TotalLine()


def sure(parsed, text):
    """The reasons a reading is not sure by itself ([] = sure). `parsed` has been through the table check."""
    t = str(text or '')
    fees = parsed.get('fees') or []
    invoice = invoice_like(t) or bool(parsed.get('invoiceRef')) or any(f.get('netRM') is not None for f in fees)
    if not invoice:
        return []                                    # a delivery order, packing list, letter or terms page
    why = []
    if _UNREADABLE.search(t):
        why.append('unreadable figures')
    if not parsed.get('invoiceRef'):
        why.append('invoice number')
    elif parsed.get('aiRefFormat') is False:
        why.append('invoice number format')
    if not parsed.get('invoiceDate'):
        why.append('invoice date')
    if not fees:
        why.append('no charge rows')
    elif any(f.get('netRM') is None for f in fees):
        why.append('amounts')
    elif not (parsed.get('tableCheck') or {}).get('validated') and _TOTAL_LINE.search(t):
        why.append('rows do not add up to the printed total')
    return why


def rank(parsed, why):
    """Which of two readings of one page is better."""
    fees = parsed.get('fees') or []
    return (not why, bool((parsed.get('tableCheck') or {}).get('validated')), bool(parsed.get('invoiceRef')),
            sum(f.get('netRM') is not None for f in fees), -len(why))


# ── 1C57 check against a quick Tesseract reading (no longer used for scanning; kept for the tests / tools) ────────
def _digits(v):
    return re.sub(r'[^0-9]', '', str(v or ''))


def _amount_forms(value):
    """'1234.5' → {'123450'}: the printed figure with its cents, whatever the separators."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return set()
    out = {_digits('%.2f' % v)}
    if abs(v - round(v)) < 0.001:
        out.add(str(int(round(v))))      # printed without cents ("1,250")
    return out


def figures(text):
    """Every printed figure of a reading, as digits only ("1,250.00" → "125000")."""
    return sorted({_digits(m.group(0)) for m in re.finditer(r'\d[\d,.]*\d|\d', str(text or ''))})


def confirm_parts(parsed, tesseract_text):
    """(amounts not seen by Tesseract, invoice number not seen by Tesseract) — each is marked on the page."""
    before = sum('Tesseract reading' in ' '.join(f.get('warnings') or []) for f in parsed.get('fees') or [])
    total = confirm(parsed, tesseract_text)
    amounts = sum('Tesseract reading' in ' '.join(f.get('warnings') or []) for f in parsed.get('fees') or []) - before
    return amounts, total - amounts


def confirm(parsed, tesseract_text):
    """Marks every fee amount and the invoice number Claude read that the Tesseract reading does not also show.
    Returns the number of figures that could not be confirmed."""
    plain = str(tesseract_text or '')
    numbers = set()
    for m in re.finditer(r'\d[\d,.]*\d|\d', plain):        # one printed figure at a time ("1,250.00", "85.00")
        numbers.add(_digits(m.group(0)))
    missing = 0
    for f in parsed.get('fees') or []:
        if f.get('netRM') is None:
            continue
        forms = _amount_forms(f.get('netRM'))
        if not any(x in numbers for x in forms):
            missing += 1
            f['warnings'] = list(f.get('warnings') or []) + ['Amount read by Claude was not found in the Tesseract reading — check it on the PDF']
    ref = re.sub(r'[^A-Z0-9]', '', str(parsed.get('invoiceRef') or '').upper())
    if ref:
        flat = re.sub(r'[^A-Z0-9]', '', plain.upper())
        tail = _digits(ref)[-4:]
        if ref not in flat and not (tail and tail in _digits(plain)):
            missing += 1
            parsed['ocrWarnings'] = list(parsed.get('ocrWarnings') or []) + ['Invoice number read by Claude was not found in the Tesseract reading — check it']
    return missing


_WORD = re.compile(r'[A-Z]{4,}')
_SKIP = {'CHARGES', 'CHARGE', 'TOTAL', 'AMOUNT', 'WITH', 'FROM', 'THAT', 'THIS', 'UNIT'}


def rows_confirm(parsed, tesseract_text):
    """1C57: an amount put on the wrong row passes the other checks (both figures are printed, the total still adds
    up). Each fee's amount must be on a Tesseract line (or right under its wrapped description) that also has a word of that
    fee's description. Returns how many fees could not be placed that way."""
    lines = [str(x) for x in str(tesseract_text or '').upper().splitlines()]
    nums = [{_digits(m.group(0)) for m in re.finditer(r'\d[\d,.]*\d|\d', x)} for x in lines]
    missing = 0
    for f in parsed.get('fees') or []:
        if f.get('netRM') is None:
            continue
        forms = _amount_forms(f.get('netRM'))
        words = [w for w in _WORD.findall(str(f.get('description') or '').upper()) if w not in _SKIP]
        if not words:
            continue
        at = [i for i, n in enumerate(nums) if forms & n]
        # its own line, or the line just above when that line has no figures (a description wrapped over the row)
        ok = any(any(w in lines[i] or (i > 0 and not re.search(r'\d[\d,]*\.\d{2}', lines[i - 1]) and w in lines[i - 1])
                     for w in words) for i in at)
        if at and not ok:
            missing += 1
            f['warnings'] = list(f.get('warnings') or []) + ['This amount is not on the same printed row as its description in the Tesseract reading — check the row on the PDF']
    return missing


_INVOICE_WORDS = re.compile(r'\b(?:TAX\s+INVOICE|INVOICE\s*(?:NO|NUMBER|DATE)|DEBIT\s+NOTE|BILL\s+NO|STATEMENT\s+OF\s+ACCOUNT)\b', re.I)
_MONEY = re.compile(r'\b\d{1,3}(?:,\d{3})*\.\d{2}\b')


def invoice_like(text):
    """A page that reads as an invoice (an invoice heading, or several money amounts) — a delivery order, packing
    list, cover letter or terms page is not, and is not read again when it gives no invoice."""
    t = str(text or '')
    return bool(_INVOICE_WORDS.search(t)) or len(_MONEY.findall(t)) >= 3
