"""V1C·21 — reads the handwritten project number on the red "INVOICE CERTIFICATION" stamp.

BoilerMech staff stamp every supplier invoice and write the project number by hand in the "PROJ NO." cell:

    INVOICE CERTIFICATION
    | PO/NO.   |                     |
    | GRN NO.  |                     |
    | PROJ NO. | AB1234   | PI NO.   |   <- this cell
    | PRICE/QTY CHECKED ...          |

Tesseract cannot read handwriting, so this module does it in three steps, with Pillow only (no numpy):
  1. find the stamp — the largest block of red ink on the page with the stamp's proportions;
  2. cut out the PROJ NO. cell, drop the red print, keep the pen ink and split it into characters;
  3. compare each character with characters of the same writer that a person already confirmed (kept in
     the database by invoice_memory). Every confirmed invoice teaches it the writer's hand, so it gets
     better with use. Codes the system already knows (printed on the invoice or seen before) are preferred.
The cell picture always goes to the review screen, so a person sees exactly what was written.
"""
import base64
import io
import re

from PIL import Image, ImageChops, ImageFilter, ImageOps

GLYPH = 12                      # a character is kept as a 12 x 12 grey picture (144 numbers, 0–15)
# Where the PROJ NO. cell sits inside the stamp (fractions of the stamp box). Same rubber stamp on every invoice.
CELL = (0.125, 0.37, 0.74, 0.575)
CODE = re.compile(r'^[A-Z]{1,3}\d{3,5}[A-Z]?$')


# ---------------------------------------------------------------- 1. the stamp
def red_mask(img):
    """255 where the pixel is stamp red: strong red, clearly more red than green and blue."""
    r, g, b = img.convert('RGB').split()
    rg = ImageChops.subtract(r, g).point(lambda v: 255 if v > 70 else 0)
    rb = ImageChops.subtract(r, b).point(lambda v: 255 if v > 50 else 0)
    rr = r.point(lambda v: 255 if v > 150 else 0)
    return ImageChops.multiply(ImageChops.multiply(rg, rb), rr)


def _components(cells, w, h):
    """4-connected groups of True cells in a flat list; yields lists of indexes."""
    seen = bytearray(w * h)
    for start in range(w * h):
        if not cells[start] or seen[start]:
            continue
        stack, group = [start], []
        seen[start] = 1
        while stack:
            i = stack.pop()
            group.append(i)
            x, y = i % w, i // w
            for j in (i - 1 if x else -1, i + 1 if x < w - 1 else -1, i - w if y else -1, i + w if y < h - 1 else -1):
                if j >= 0 and cells[j] and not seen[j]:
                    seen[j] = 1
                    stack.append(j)
        yield group


def find_stamp(img):
    """Box (x0, y0, x1, y1) of the certification stamp in img, or None."""
    img = img.convert('RGB')
    W, H = img.size
    if W < 300 or H < 300:
        return None
    step = max(4, W // 200)                              # ~200 cells across the page
    grid = red_mask(img).resize((W // step, H // step), Image.BOX)
    gw, gh = grid.size
    cells = [v > 20 for v in grid.getdata()]
    best = None
    for group in _components(cells, gw, gh):
        if len(group) < 40:
            continue
        xs = [i % gw for i in group]
        ys = [i // gw for i in group]
        x0, x1, y0, y1 = min(xs), max(xs) + 1, min(ys), max(ys) + 1
        bw, bh = x1 - x0, y1 - y0
        if not (1.35 <= bw / max(bh, 1) <= 2.3 and bw >= gw * 0.16 and bw <= gw * 0.6):
            continue
        if best is None or len(group) > best[0]:
            best = (len(group), (x0 * step, y0 * step, x1 * step, y1 * step))
    if not best:
        return None
    x0, y0, x1, y1 = best[1]
    # tighten to the red pixels (the grid is coarse)
    box = red_mask(img.crop((max(0, x0 - step), max(0, y0 - step), min(W, x1 + step), min(H, y1 + step)))).getbbox()
    if not box:
        return None
    return (max(0, x0 - step) + box[0], max(0, y0 - step) + box[1], max(0, x0 - step) + box[2], max(0, y0 - step) + box[3])


# ---------------------------------------------------------------- 2. the pen ink in the cell
def project_cell(img, stamp=None, cell=CELL):
    stamp = stamp or find_stamp(img)
    if not stamp:
        return None
    x0, y0, x1, y1 = stamp
    w, h = x1 - x0, y1 - y0
    return img.convert('RGB').crop((x0 + int(cell[0] * w), y0 + int(cell[1] * h), x0 + int(cell[2] * w), y0 + int(cell[3] * h)))


def ink(cell_img):
    """'1'-mode-like L picture: 255 = pen ink (dark, not stamp red), 0 = paper."""
    gray = cell_img.convert('L').point(lambda v: 255 if v < 135 else 0)
    return ImageChops.subtract(gray, red_mask(cell_img))


def _pixels(mask):
    w, h = mask.size
    return [v > 0 for v in mask.getdata()], w, h


def characters(mask):
    """Split the ink into characters, left to right. Returns [(x0, y0, x1, y1, set_of_pixel_indexes)]."""
    pix, w, h = _pixels(mask)
    comps = []
    for group in _components(pix, w, h):
        xs = [i % w for i in group]
        ys = [i // w for i in group]
        bx0, bx1, by0, by1 = min(xs), max(xs) + 1, min(ys), max(ys) + 1
        if len(group) < max(25, w * h // 4000):
            continue                                             # specks
        if by1 - by0 < h * 0.22 and bx1 - bx0 < h * 0.22:
            continue                                             # dots, ticks
        if bx1 - bx0 > h * 3 and by1 - by0 < h * 0.25:
            continue                                             # stray line from a signature
        if by0 <= 2 and by1 >= h - 2 and bx1 - bx0 < max(6, h * 0.12):
            continue                                             # the stamp's own border, not red enough
        comps.append([bx0, by0, bx1, by1, set(group)])
    if not comps:
        return []
    comps.sort(key=lambda c: c[0])
    merged = []
    for c in comps:                                              # strokes of one character overlap in x
        if merged:
            m = merged[-1]
            overlap = m[2] - c[0]
            if overlap > 0.55 * min(c[2] - c[0], m[2] - m[0]):
                merged[-1] = [min(m[0], c[0]), min(m[1], c[1]), max(m[2], c[2]), max(m[3], c[3]), m[4] | c[4]]
                continue
        merged.append(c)
    # characters written touching each other: split a box much wider than the usual character
    heights = sorted(c[3] - c[1] for c in merged)
    usual = heights[len(heights) // 2] * 0.75 or 1
    out = []
    for c in merged:
        wide = c[2] - c[0]
        n = int(round(wide / usual)) if wide > usual * 1.6 else 1
        if n <= 1:
            out.append(c)
            continue
        cuts = _cuts(c, w, n)
        edges = [c[0]] + cuts + [c[2]]
        for a, b in zip(edges, edges[1:]):
            part = {i for i in c[4] if a <= i % w < b}
            if part:
                ys = [i // w for i in part]
                out.append([a, min(ys), b, max(ys) + 1, part])
    return [tuple(c) for c in out]


def _cuts(c, w, n):
    """n-1 cut columns at the thinnest places near the even split points."""
    x0, x1 = c[0], c[2]
    col = {}
    for i in c[4]:
        col[i % w] = col.get(i % w, 0) + 1
    cuts = []
    for k in range(1, n):
        target = x0 + (x1 - x0) * k / n
        span = (x1 - x0) / n * 0.35
        best = min((x for x in range(int(target - span), int(target + span) + 1) if x0 < x < x1),
                   key=lambda x: (col.get(x, 0), abs(x - target)), default=int(target))
        cuts.append(best)
    return sorted(cuts)


def glyph(char, w):
    """144 numbers 0–15: the character centred in a square, strokes thickened, shrunk to 12 x 12."""
    x0, y0, x1, y1, pix = char
    cw, ch = x1 - x0, y1 - y0
    side = max(cw, ch) + 4
    im = Image.new('L', (side, side), 0)
    ox, oy = (side - cw) // 2, (side - ch) // 2
    put = im.putpixel
    for i in pix:
        put((i % w - x0 + ox, i // w - y0 + oy), 255)
    k = max(3, (side // 18) | 1)
    im = im.filter(ImageFilter.MaxFilter(k)).resize((GLYPH, GLYPH), Image.BOX)
    return tuple(v * 16 // 256 for v in im.getdata())


def unit(g):
    """The glyph centred on its mean and scaled to length 1, so ink thickness and pressure matter less."""
    m = sum(g) / len(g)
    v = [x - m for x in g]
    n = sum(x * x for x in v) ** 0.5 or 1.0
    return tuple(x / n for x in v)


def distance(a, b):
    """0 = the same shape, about 1.4 = unrelated. Takes unit() vectors."""
    return max(0.0, 2.0 - 2.0 * sum(x * y for x, y in zip(a, b))) ** 0.5


def prepare(memory):
    """{char: [glyph]} → {char: [unit vector]} (do this once per scan)."""
    return {c: [unit(g) for g in gs] for c, gs in (memory or {}).items()}


# ---------------------------------------------------------------- 3. reading
class Ink:
    """The pen ink of one cell, ready to be cut into characters at any column."""

    def __init__(self, mask):
        pix, self.w, self.h = _pixels(mask)
        keep = set()
        for c in characters(mask):
            keep |= c[4]
        self.pix = keep
        cols = {}
        for i in keep:
            cols[i % self.w] = cols.get(i % self.w, 0) + 1
        self.cols = cols
        self.x0 = min(cols) if cols else 0
        self.x1 = max(cols) + 1 if cols else 0
        self.chars = characters(mask)
        hs = sorted(c[3] - c[1] for c in self.chars) or [self.h // 2]
        self.size = max(6, hs[len(hs) // 2])
        self._cache = {}

    def cuts(self):
        """Columns where a cut between two characters is plausible."""
        pts = {self.x0, self.x1}
        for c in self.chars:
            pts.add(c[0]); pts.add(c[2])
        for x in range(self.x0 + 1, self.x1 - 1):
            v = self.cols.get(x, 0)
            if v == 0:
                if self.cols.get(x - 1, 0) or self.cols.get(x + 1, 0):
                    pts.add(x)                               # edges of a gap only
            elif v <= 1 or (v <= self.cols.get(x - 1, 0) and v <= self.cols.get(x + 1, 0) and v <= self.size * 0.25):
                pts.add(x)
        pts = sorted(pts)
        thin = [pts[0]]
        for x in pts[1:]:                                    # keep one cut per 3 px
            if x - thin[-1] >= 3:
                thin.append(x)
        if thin[-1] != self.x1:
            thin.append(self.x1)
        return thin

    def piece(self, a, b):
        key = (a, b)
        if key not in self._cache:
            part = [i for i in self.pix if a <= i % self.w < b]
            if len(part) < 12:
                self._cache[key] = (None, 0)
            else:
                ys = [i // self.w for i in part]
                xs = [i % self.w for i in part]
                self._cache[key] = (glyph((min(xs), min(ys), max(xs) + 1, max(ys) + 1, part), self.w), max(xs) + 1 - min(xs))
        return self._cache[key]

    def empty(self, a, b):
        return not any(self.cols.get(x) for x in range(a, b))


def best_cut(inkcells, code, memory, cuts=None):
    """Cut the ink into len(code) characters so that each looks most like the code's character.

    Returns (mean distance, glyphs) or (None, []) when it cannot be done."""
    chars = [c for c in code if not c.isspace()]
    n = len(chars)
    if not n or not inkcells.pix:
        return None, []
    cuts = cuts or inkcells.cuts()
    lo, hi = inkcells.size * 0.25, inkcells.size * 1.6
    P = len(cuts)
    INF = float('inf')
    best = [[INF] * P for _ in range(n + 1)]
    back = [[-1] * P for _ in range(n + 1)]
    best[0][0] = 0.0
    for k in range(1, n + 1):
        for j in range(1, P):
            for i in range(j - 1, -1, -1):
                if best[k - 1][i] == INF:
                    continue
                g, width = inkcells.piece(cuts[i], cuts[j])
                if g is None:
                    if cuts[j] - cuts[i] > 3 * hi:
                        break
                    continue
                if width > hi:
                    break
                if width < lo:
                    continue
                d = _closest(g, chars[k - 1], memory)
                if d >= NO_SAMPLE:
                    d += 0.3 * abs(width / inkcells.size - 0.7)     # unknown character: prefer an ordinary width
                if best[k - 1][i] + d < best[k][j]:
                    best[k][j] = best[k - 1][i] + d
                    back[k][j] = i
    if best[n][P - 1] == INF:
        return None, []
    glyphs, j = [], P - 1
    for k in range(n, 0, -1):
        i = back[k][j]
        glyphs.append(inkcells.piece(cuts[i], cuts[j])[0])
        j = i
    return best[n][P - 1] / n, glyphs[::-1]


NO_SAMPLE = 1.0        # distance used for a character this writer has not been seen writing yet
SURE = 0.62            # mean distance below which a match is trusted …
MARGIN = 0.08          # … when the next best code is at least this much worse
_SEEN = {}


def _closest(g, ch, memory):
    """Distance from glyph g to the nearest confirmed sample of character ch (cached per scan)."""
    key = (id(memory), g, ch)
    if key not in _SEEN:
        if len(_SEEN) > 50000:
            _SEEN.clear()
        samples = memory.get(ch) or memory.get({'0': 'O', 'O': '0', '1': 'I', 'I': '1'}.get(ch, ''), [])
        u = unit(g)
        _SEEN[key] = min((distance(u, s) for s in samples), default=NO_SAMPLE)
    return _SEEN[key]


def _fixed(glyphs, code, memory):
    """Mean distance when the already separated characters are read as `code`."""
    return sum(_closest(g, c, memory) for g, c in zip(glyphs, code)) / len(code)


def read(img, memory=None, known=(), printed=()):
    """Read the stamp on one page picture.

    memory  : {char: [glyph, ...]} confirmed characters of earlier invoices
    known   : project codes the system already knows
    printed : project codes printed on this invoice (strongest hint)
    Returns None when there is no stamp, else a dict with project, confidence, picture, glyphs …
    """
    stamp = find_stamp(img)
    if not stamp:
        return None
    cell = project_cell(img, stamp)
    mask = ink(cell)
    out = {'stamp': list(stamp), 'project': '', 'confidence': 'none', 'glyphs': [], 'reading': '',
           'picture': _picture(cell), 'candidates': []}
    cells = Ink(mask)
    if not cells.pix:
        out['note'] = 'Stamp found but the PROJ NO. cell is empty'
        return out
    memory = prepare(memory)
    w = mask.size[0]
    out['glyphs'] = [glyph(c, w) for c in cells.chars]
    out['raw'] = list(out['glyphs'])                     # characters as the ink separates them
    out['reading'] = ''.join(_nearest(unit(g), memory)[0] or '?' for g in out['glyphs'])
    pool = []
    for code in list(printed) + list(known):
        code = _norm(code)
        if code and code not in pool:
            pool.append(code)
    cuts = cells.cuts()
    scored = []
    n = len(out['glyphs'])
    for code in pool[:400]:
        if len(code) == n:
            s, glyphs = _fixed(out['glyphs'], code, memory), out['glyphs']
        elif abs(len(code) - n) <= 2:
            s, glyphs = best_cut(cells, code, memory, cuts)
            if s is not None:
                s += 0.04 * abs(len(code) - n)          # re-cutting the ink is less certain
        else:
            continue
        if s is not None:
            scored.append((s, 0 if code in printed else 1, code, glyphs))
    scored.sort(key=lambda t: (t[0], t[1]))
    out['candidates'] = [{'code': c, 'score': round(s, 3)} for s, _, c, _ in scored[:5]]
    if scored:
        s, _, code, glyphs = scored[0]
        second = scored[1][0] if len(scored) > 1 else s + 99
        out['project'] = code
        out['glyphs'] = glyphs                     # cut the way the chosen code fits best
        learned = sum(len(v) for v in memory.values())
        if learned >= 60 and s < SURE and second - s >= MARGIN:
            out['confidence'] = 'high'
        elif code in printed:
            out['confidence'] = 'printed'
        else:
            out['confidence'] = 'check'
    elif CODE.match(out['reading']):
        out['project'] = out['reading']
        out['confidence'] = 'check'
    return out


def _norm(code):
    return re.sub(r'\s+', '', str(code or '').upper())


def _nearest(g, memory):
    best = ('', 9.0)
    for ch, samples in memory.items():
        for s in samples:
            d = distance(g, s)
            if d < best[1]:
                best = (ch, d)
    return best


def _picture(cell):
    im = cell.copy()
    im.thumbnail((360, 90))
    buf = io.BytesIO()
    im.convert('RGB').save(buf, format='PNG', optimize=True)
    return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode('ascii')


def cut_for(picture, code, memory=None):
    """Glyphs of a confirmed code, cut from the cell picture kept with the scan; [] when they do not line up."""
    try:
        raw = base64.b64decode(str(picture).split(',', 1)[1])
        cell = Image.open(io.BytesIO(raw)).convert('RGB')
    except Exception:
        return []
    mask = ink(cell)
    cells = Ink(mask)
    code = _norm(code)
    if not cells.pix or not code:
        return []
    w = mask.size[0]
    if len(cells.chars) == len(code):
        return [glyph(c, w) for c in cells.chars]
    if abs(len(cells.chars) - len(code)) > 1:
        return []                                   # e.g. two projects written, one confirmed: do not guess
    memory = prepare(memory)
    score, glyphs = best_cut(cells, code, memory)
    if score is None or (score > 0.8 and any(memory.get(c) for c in code)):
        return []
    return glyphs


def teach(code, glyphs):
    """[(char, glyph)] for a confirmed project code, or [] when the characters cannot be lined up."""
    chars = list(_norm(code))
    if not glyphs or len(chars) != len(glyphs):
        return []
    return [(c, g) for c, g in zip(chars, glyphs) if c.isalnum() or c in '/&-']
