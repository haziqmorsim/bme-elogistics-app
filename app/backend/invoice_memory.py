"""V1C·21 — Invoice Intelligence remembers what people confirmed, so the next invoice is read better.

Every time an invoice is imported (after a person checked it), this module keeps:
  * the project number, and how the person who stamps invoices writes each character of it
    (the handwritten "PROJ NO." on the red INVOICE CERTIFICATION stamp) — see stamp_reader;
  * printed shipment keys (container numbers, job / B/L references) → that project;
  * the supplier's fee names as confirmed, and every OCR wording a person corrected
    ("Trandport Charges" → "Transport Charges"), per supplier;
  * the supplier's layout facts (which reader validated its totals, its usual fee names).
On the next scan of any invoice from that supplier, these are applied before anyone sees the result.
Only wording, codes and 12 x 12 character pictures are stored — never amounts, never the PDF.
"""
import difflib
import json
import re
import threading
from datetime import datetime, timezone
from pathlib import Path

import db_backend as db

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
MAX_GLYPHS_PER_CHAR = 40
GUESS = 0.65        # a stamp reading worse than this is not offered as the project
CLOSE = 0.03        # … nor one that the next code fits almost as well
_ready = False
_lock = threading.Lock()
CONTAINER = re.compile(r'\b([A-Z]{4})\s?(\d{7})\b')
PROJECT = re.compile(r'\b([A-Z]{2})([0-9OQDIL]{4})([A-Z]?)\b')
STOP_PREFIX = {'RM', 'NO', 'OF', 'BL', 'PO', 'DO', 'IV', 'SR', 'ZR', 'TX', 'ML', 'KG', 'PK'}


def _note(obj, key, text):
    if not isinstance(obj.get(key), list):
        obj[key] = list(obj.get(key) or [])
    obj[key].append(text)


def _now():
    return datetime.now(timezone.utc).isoformat()


def _connect():
    global _ready
    cx = db.connect(DB, timeout=15)
    if not _ready:
        with _lock:
            if not _ready:
                cx.execute('CREATE TABLE IF NOT EXISTS bm_invoice_memory (kind TEXT NOT NULL, supplier TEXT NOT NULL, '
                           'mkey TEXT NOT NULL, value TEXT NOT NULL, uses INTEGER NOT NULL DEFAULT 1, '
                           'updated_at TEXT NOT NULL, PRIMARY KEY (kind, supplier, mkey))')
                cx.execute('CREATE TABLE IF NOT EXISTS bm_stamp_glyphs (ch TEXT NOT NULL, vec TEXT NOT NULL, '
                           'created_at TEXT NOT NULL, PRIMARY KEY (ch, vec))')
                cx.commit()
                _ready = True
    return cx


def norm(text):
    s = str(text or '').upper()
    s = re.sub(r'[^A-Z0-9/&]+', ' ', s)
    return ' '.join(s.split())[:200]


def supplier_key(name):
    s = norm(name)
    s = re.sub(r'\b(?:SDN|BHD|BERHAD|S/B|PTE|LTD|LIMITED|CO|COMPANY|M|MALAYSIA)\b', ' ', s)
    return ' '.join(s.split())[:120]


def project_code(text):
    """'AB1234', 'CD0811T & AB0818' → 'AB1234', 'CD0811T&AB0818' (spaces removed, upper case)."""
    return re.sub(r'\s+', '', str(text or '').upper())[:40]


# ------------------------------------------------------------------ reading the memory
def load(supplier=''):
    """Everything needed to improve one scan."""
    out = {'glyphs': {}, 'projects': [], 'keys': {}, 'fixes': {}, 'names': [], 'profile': {}}
    try:
        with _connect() as cx:
            # 1C33: both lists through the compressed snapshot (read on every scan, they only grow): a fingerprint
            # when nothing was learned since
            import snapshots
            glyph_rows = snapshots.cached(cx, 'stamp_glyphs',
                "SELECT count(*) || ':' || coalesce(max(created_at), '') FROM bm_stamp_glyphs", (),
                lambda c: [[ch, vec] for ch, vec in c.execute('SELECT ch, vec FROM bm_stamp_glyphs ORDER BY created_at DESC').fetchall()])
            for ch, vec in glyph_rows:
                bucket = out['glyphs'].setdefault(ch, [])
                if len(bucket) < MAX_GLYPHS_PER_CHAR:
                    bucket.append(decode(vec))
            rows = snapshots.cached(cx, 'invoice_memory',
                "SELECT count(*) || ':' || coalesce(max(updated_at), '') || ':' || coalesce(sum(uses), 0) FROM bm_invoice_memory", (),
                lambda c: [list(r) for r in c.execute('SELECT kind, supplier, mkey, value FROM bm_invoice_memory').fetchall()])
    except Exception:
        return out
    sk = supplier_key(supplier)
    for kind, sup, key, value in rows:
        if kind == 'project':
            out['projects'].append(key)
        elif kind == 'key':
            out['keys'][key] = value
        elif kind == 'fix' and (not sk or sup == sk):
            out['fixes'].setdefault(sup, {})[key] = value
        elif kind == 'name':
            out.setdefault('namesBySupplier', {}).setdefault(sup, []).append(value)
        elif kind == 'profile':
            try:
                out['profile'][sup] = json.loads(value)
            except ValueError:
                pass
    return out


def encode(glyph):
    return ''.join('%x' % max(0, min(15, int(v))) for v in glyph)


def decode(text):
    return tuple(int(c, 16) for c in str(text or ''))


def printed_projects(texts, known=()):
    """Project codes printed anywhere on the invoice ('PBO908' is read as PB0908)."""
    prefixes = {project_code(k)[:2] for k in known if len(project_code(k)) >= 6}
    out = []
    for t in texts:
        for a, digits, tail in PROJECT.findall(str(t or '').upper()):
            if a in STOP_PREFIX or (prefixes and a not in prefixes):
                continue
            d = digits.translate(str.maketrans('OQDIL', '00011'))
            if not d.isdigit():
                continue
            code = a + d + tail
            if code not in out:
                out.append(code)
    return out


def labelled_projects(lines, known):
    """'PROJECT NO 20579 / 0405' → TO0579/TO0405 when the digits fit exactly one known code each."""
    out = []
    for line in lines:
        m = re.search(r'\bPROJ(?:ECT)?\s*(?:NO|NUMBER)?\.?\s*[:\-]?\s*([A-Z0-9 /&.,-]{3,40})', str(line).upper())
        if not m:
            continue
        parts = []
        for chunk in re.split(r'[/&,]', m.group(1)):
            if re.match(r'^\s*[A-Z]{1,3}\d{4}-\d{2,4}\b', chunk):
                continue    # 1C53: the forwarder's own job file ("JL2601-077"): its year-month digits are not a project
            digits = re.findall(r'\d{4,6}', chunk.replace('O', '0'))
            if not digits:
                continue
            tail = digits[-1][-4:]
            hits = sorted({k for k in known if re.fullmatch(r'[A-Z]{1,3}' + tail + r'[A-Z]?', k) and k[:2] not in STOP_PREFIX})
            if len(hits) != 1:
                parts = []
                break
            parts.append(hits[0])
        if parts:
            code = '/'.join(parts)
            whole = [k for k in known if k == code]
            out.append(whole[0] if whole else code)
    return out


def containers(texts):
    out = []
    for t in texts:
        for a, b in CONTAINER.findall(str(t or '').upper()):
            if a + b not in out:
                out.append(a + b)
    return out


# ------------------------------------------------------------------ applying it to a scan
def _texts(doc):
    texts = [doc.get('invoiceRef'), doc.get('shipment'), doc.get('container'), doc.get('equipmentEvidence'),
             str(doc.get('projectCandidates') or ''), str(doc.get('projectEvidence') or '')]
    texts += [str(t).replace('$', 'S') for t in doc.get('printedRefs') or []]
    for f in doc.get('fees') or []:
        texts += [f.get('description'), f.get('rawText'), f.get('originalOcrDescription')]
    return [t for t in texts if t]


def _facts_differ(a, b):
    """Two fee names that differ in a number, or in a whole word that is not a near spelling of a word of the other."""
    wa, wb = set(re.findall(r'[a-z0-9]+', a.lower())), set(re.findall(r'[a-z0-9]+', b.lower()))
    for x, other in ((wa - wb, wb), (wb - wa, wa)):
        for w in x:
            if any(ch.isdigit() for ch in w):
                return True
            if len(w) >= 3 and not difflib.get_close_matches(w, list(other), n=1, cutoff=0.75):
                return True
    return False


def fix_description(desc, sup, mem):
    """Corrections people made before for this supplier, then a snap to the supplier's confirmed fee names."""
    key = norm(desc)
    fixes = mem.get('fixes', {}).get(sup, {})
    if key in fixes:
        return fixes[key], 'corrected before'
    names = mem.get('namesBySupplier', {}).get(sup, [])
    # 1C86: a lorry trip's description names its route ("Subang Jaya → Kluang") — snapping it to a near fee name of the
    # same supplier turned it into another trip's route ("Subang Jaya → Terong"). Never snap a route, and never when
    # the two differ in a number or a word that is not just a spelling slip.
    if '→' in str(desc or '') or re.search(r'\bfrom\b.+\bto\b', str(desc or ''), re.I):
        return desc, ''
    if key and names and key not in {norm(n) for n in names}:
        best = difflib.get_close_matches(key, [norm(n) for n in names], n=1, cutoff=0.86)
        if best and not _facts_differ(key, best[0]):
            for n in names:
                if norm(n) == best[0]:
                    return n, 'supplier fee name'
    return desc, ''


def apply(scan, pages=None, known=()):
    """Improve a scan result in place.

    pages : {page number: PIL image} — page pictures for the stamp (None = no stamp reading)
    known : project numbers already in the system (Journey records etc.)
    """
    import stamp_reader
    invoices = scan.get('invoices') or []
    if not invoices:
        return scan
    mem = load()
    known_all = []
    for code in list(mem['projects']) + [project_code(k) for k in known]:
        for part in [code] + (re.split(r'[&/]', code) if re.search(r'[&/]', code) else []):
            if part and part not in known_all and re.match(r'^[A-Z]{1,3}\d', part):
                known_all.append(part)
    used_stamps = set()
    for doc in invoices:
        sup = supplier_key(doc.get('supplier'))
        fixed = 0
        for f in doc.get('fees') or []:
            new, why = fix_description(f.get('description'), sup, mem)
            if why and new != f.get('description'):
                _note(f, 'warnings', 'Description from memory (%s): was "%s"' % (why, f.get('description')))
                f['description'] = new
                fixed += 1
            f['scannedDescription'] = f.get('description')
        texts = _texts(doc)
        printed = printed_projects(texts, known_all) or labelled_projects(doc.get('printedRefs') or [], known_all)
        boxes = containers(texts)
        remembered = [mem['keys'][b] for b in boxes if b in mem['keys']]
        stamp = None
        if pages:
            for p in doc.get('pages') or []:
                if p in used_stamps or p not in pages:
                    continue
                try:
                    stamp = stamp_reader.read(pages[p], mem['glyphs'], known=known_all + remembered, printed=printed)
                except Exception as exc:                                   # never lose a scan over the stamp
                    _note(doc, 'ocrWarnings', 'Stamp not read: ' + type(exc).__name__)
                    stamp = None
                if stamp:
                    stamp['page'] = p
                    used_stamps.add(p)
                    break
        current = project_code(doc.get('shipment'))
        if re.match(r'^(?!MP|PB|ST|MT\d{4}\b)[A-Z]{1,3}\d{4}-\d{2,4}(?:/|$)', current) and not printed_projects([current], known_all):
            # 1C23: "PROJECT NO : JL2609-026/LE0101-023" on a forwarder's invoice is the forwarder's own job file,
            # not a BoilerMech project — kept as a reference, the project comes from the stamp / memory / the user
            doc['supplierJobRef'] = doc.get('shipment')
            _note(doc, 'warnings', 'Supplier job no. %s is not a BoilerMech project number — project taken from the stamp, or enter it.' % doc.get('shipment'))
            doc['shipment'] = ''
            for f in doc.get('fees') or []:
                if project_code(f.get('shipment')) == current:
                    f['shipment'] = ''
            current = ''
        choice, how = '', ''
        best = (stamp or {}).get('candidates') or []
        score = best[0]['score'] if best else 9.0
        second = best[1]['score'] if len(best) > 1 else 9.0
        readable = bool(stamp and stamp.get('project')) and score <= GUESS and second - score >= CLOSE
        if stamp and stamp.get('confidence') == 'high':
            choice, how = stamp['project'], 'handwritten stamp (matches the writer\'s confirmed characters)'
        elif printed:
            ranked = [c['code'] for c in best if c['code'] in printed] if readable else []
            choice = ranked[0] if ranked else printed[0]
            how = 'printed on the invoice' + (' and on the stamp' if ranked else '')
        elif remembered:
            choice, how = remembered[0], 'remembered from container ' + boxes[0]
        elif readable:
            choice, how = stamp['project'], 'handwritten stamp — please compare with the picture'
        if stamp and not readable and stamp.get('confidence') != 'high':
            stamp['project'] = ''                    # not enough handwriting learned yet: show the picture only
            stamp['confidence'] = 'learning'
        # a fee that names exactly one other printed project belongs to that project ('Extra Certificate (PB0818)')
        per_fee = {}
        for i, f in enumerate(doc.get('fees') or []):
            own = printed_projects([f.get('description')], known_all)
            if len(own) == 1 and choice and own[0] != choice:
                per_fee[i] = own[0]
        if choice and not current:
            doc['shipment'] = choice
            for i, f in enumerate(doc.get('fees') or []):
                if not f.get('shipment'):
                    f['shipment'] = per_fee.get(i, choice)
                    if i in per_fee:
                        _note(f, 'warnings', 'Project %s printed on this fee line' % per_fee[i])
        if stamp:
            doc['projectStamp'] = {
                'page': stamp.get('page'), 'project': stamp.get('project', ''), 'confidence': stamp.get('confidence'),
                'reading': stamp.get('reading', ''), 'candidates': stamp.get('candidates', []),
                'picture': stamp.get('picture', '')}
        doc['projectSource'] = how or ('kept as scanned' if current else 'not found')
        if choice and (not stamp or stamp['confidence'] != 'high') and not current:
            _note(doc, 'warnings', 'Project number %s: %s. Confirm it before import.' % (choice, how))
        if fixed:
            _note(doc, 'ocrWarnings', '%d fee name(s) corrected from what was confirmed before' % fixed)
    return scan


def page_pictures(blob, page_numbers, dpi=200):
    """{page: PIL image} rendered from the PDF (only the pages that hold invoices)."""
    import pymupdf as fitz
    from PIL import Image
    out = {}
    doc = fitz.open(stream=blob, filetype='pdf')
    try:
        for p in sorted(set(page_numbers)):
            if 1 <= p <= len(doc):
                pix = doc[p - 1].get_pixmap(matrix=fitz.Matrix(dpi / 72.0, dpi / 72.0), alpha=False)
                out[p] = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    finally:
        doc.close()
    return out


# ------------------------------------------------------------------ learning from an import
def learn(request):
    """Called after a successful import. Never raises; returns what was learned."""
    try:
        return _learn(request)
    except Exception as exc:
        return {'error': type(exc).__name__}


def _learn(request):
    doc = request.get('invoice') or {}
    lines = request.get('lines') or []
    sup = supplier_key(doc.get('supplier'))
    projects = {project_code(l.get('shipment') or doc.get('shipment')) for l in lines} - {''}
    if len(projects) > 1 and project_code(doc.get('shipment')) in projects:
        projects = {project_code(doc.get('shipment'))}          # one line belongs elsewhere; the invoice's own project
    at = _now()
    learned = {'project': '', 'glyphs': 0, 'fixes': 0, 'names': 0, 'keys': 0}
    with _connect() as cx:
        def put(kind, s, key, value):
            cx.execute('INSERT INTO bm_invoice_memory(kind,supplier,mkey,value,uses,updated_at) VALUES(?,?,?,?,1,?) '
                       'ON CONFLICT(kind,supplier,mkey) DO UPDATE SET value=excluded.value,'
                       'uses=bm_invoice_memory.uses+1,updated_at=excluded.updated_at', (kind, s, key[:200], value[:400], at))
        if len(projects) == 1:
            project = projects.pop()
            learned['project'] = project
            put('project', '', project, project)
            for box in containers(_texts(doc)):
                put('key', '', box, project)
                learned['keys'] += 1
            stamp = doc.get('projectStamp') or {}
            if stamp.get('picture'):
                import stamp_reader
                current = {}
                for ch, vec in cx.execute('SELECT ch, vec FROM bm_stamp_glyphs').fetchall():
                    current.setdefault(ch, []).append(decode(vec))
                glyphs = stamp_reader.cut_for(stamp['picture'], project, current)
                for ch, g in stamp_reader.teach(project, glyphs):
                    cx.execute('INSERT INTO bm_stamp_glyphs(ch,vec,created_at) VALUES(?,?,?) ON CONFLICT(ch,vec) DO NOTHING',
                               (ch, encode(g), at))
                    learned['glyphs'] += 1
        if sup:
            for l in lines:
                final = ' '.join(str(l.get('description') or '').split())
                if not final:
                    continue
                put('name', sup, norm(final), final)
                learned['names'] += 1
                before = l.get('scannedDescription') or l.get('originalOcrDescription')
                if before and norm(before) != norm(final):
                    put('fix', sup, norm(before), final)
                    learned['fixes'] += 1
            check = doc.get('tableCheck') or {}
            profile = {'reader': check.get('reader') or '', 'validated': bool(check.get('validated')),
                       'stampPage': (doc.get('projectStamp') or {}).get('page'), 'pages': len(doc.get('pages') or [])}
            put('profile', sup, 'layout', json.dumps(profile))
        cx.commit()
    return learned


def summary():
    """For the admin / status page: how much has been learned."""
    try:
        with _connect() as cx:
            g = cx.execute('SELECT COUNT(*) FROM bm_stamp_glyphs').fetchone()[0]
            rows = cx.execute('SELECT kind, COUNT(*) FROM bm_invoice_memory GROUP BY kind').fetchall()
    except Exception as exc:
        return {'error': type(exc).__name__}
    out = {'stampCharacters': g}
    out.update({k: n for k, n in rows})
    return out
