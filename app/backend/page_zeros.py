"""BoilerMech 1D03 · the 0 of a dot-matrix printer or a typewriter face: with a stroke or a dot through it.

Tesseract reads such a 0 as a 6, an 8 or an @ — "1,090.00" came as 1,696.66 — and all its readings of the page agree. The print
itself is plain to see: a ring with straight sides all the way round, and in it a stroke from the lower left to the upper right (or a
dot) with white on both sides of it. No 6, 8 or 9 is closed all round like that. Where the page's 0s are printed so, what is inside
them is painted white before the page is read; every reading after that sees an ordinary 0.

    spots = find(grey, data)        data: pytesseract.image_to_data of the same picture → [] or the insides of the 0s, as fractions
    clear = wipe(grey, spots)       works on the same page at any other size

Pillow only."""
import re

W, H = 16, 24                                                     # a glyph's own box, in cells
_SOME = re.compile(r'[\d@\u00d8\u00f8\u03b8]')


def _flat(img):
    return list((getattr(img, 'get_flattened_data', None) or img.getdata)())


def _glyphs(ink):
    """The glyphs of a word standing apart: [(x0, y0, x1, y1)] in the pixels of the crop. ink: 255 = print."""
    from PIL import Image
    w, h = ink.size
    cols = _flat(ink.resize((w, 1), Image.BOX))
    out, x = [], 0
    while x < w:
        if cols[x] * h < 255 * 1.5:
            x += 1
            continue
        a = x
        while x < w and cols[x] * h >= 255 * 1.5:
            x += 1
        box = ink.crop((a, 0, x, h)).getbbox()
        if box and x - a >= 4:
            out.append((a, box[1], x, box[3]))
    return out


def _side(v, rows, right, lim=110):
    """How far in from its side (in cells) the print begins, on average over these rows."""
    out = 0.0
    for y in rows:
        r = v[y * W:y * W + W]
        r = r[::-1] if right else r
        x = next((i for i in range(W) if r[i] >= lim), W)
        out += x - (r[x] - lim) / max(1, r[x] - r[x - 1]) if 0 < x < W else x
    return out / len(rows)


def _kind(cell):
    """'mark' for a 0 with something in it, 'plain' for one without, '' for everything else. cell: W × H greys, 255 = print."""
    v = _flat(cell)
    m = lambda x0, x1, y0, y1: sum(v[y * W + x] for y in range(y0, y1) for x in range(x0, x1)) / ((x1 - x0) * (y1 - y0))
    top, foot = m(6, 10, 0, 3), m(6, 10, H - 3, H)
    if min(top, foot) < 80 or max(m(0, 2, 0, 2), m(W - 2, W, 0, 2), m(0, 2, H - 2, H), m(W - 2, W, H - 2, H)) > 125:    # open, or square corners: a D, a B
        return ''
    mid = m(7, 9, 10, 14)
    # its sides: widest in the middle (an 8 has a waist there), alike above and below (a 6 is open at the upper right, a 9 at the lower left)
    ring = True
    for right in (False, True):
        up, half, low = (_side(v, rows, right) for rows in (range(5, 8), range(10, 14), range(16, 19)))
        ring = ring and half <= min(up, low) + .45 and half <= 1.6 and abs(up - low) <= 1.2
    if ring:
        return 'mark' if mid >= 90 else 'plain' if mid < 70 else ''
    # thin print with gaps in the ring: the stroke itself, from the lower left to the upper right with white on both sides
    ul, ur, ll, lr = m(4, 7, 6, 10), m(9, 12, 6, 10), m(4, 7, 14, 18), m(9, 12, 14, 18)
    round_ = min(top, foot, m(0, 3, 9, 15), m(W - 3, W, 9, 15), m(0, 4, 5, 9), m(W - 4, W, 5, 9), m(0, 4, 15, 19), m(W - 4, W, 15, 19))
    return 'mark' if round_ >= 95 and mid >= 90 and max(ul, lr) + 35 < min(ur, ll) and max(ul, lr) < 120 else ''


def _waist(v):
    """How much narrower a glyph is in the middle than above or below it: 0 for a 0, 1 to 3 for an 8."""
    return max(_side(v, range(10, 14), r) - min(_side(v, range(5, 8), r), _side(v, range(16, 19), r)) for r in (False, True))


def _norm(v):
    n = len(v)
    m = sum(v) / n
    d = sum((x - m) ** 2 for x in v) ** .5
    return [(x - m) / max(1e-6, d) for x in v]


def _shifted(v, dx, dy):
    """The cell moved by one place, its edge taken from the other side."""
    rows = [v[y * W:y * W + W] for y in range(H)]
    rows = rows[-dy % H:] + rows[:-dy % H] if dy else rows
    return [x for r in rows for x in (r[-dx % W:] + r[:-dx % W] if dx else r)]


def _likeness(cells, those):
    """How much each cell looks like the average of those (correlation, the best of five places)."""
    from operator import mul
    mean = _norm([sum(c) / len(those) for c in zip(*(cells[k] for k in those))])
    ways = [mean] + [_shifted(mean, dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    return [max(sum(map(mul, c, t)) for t in ways) for c in (_norm(c) for c in cells)]


def _limit(like):
    """From which likeness on a glyph is one of those 0s: where the row of likenesses has its widest gap."""
    s = [.84] + sorted((x for x in like if .56 <= x <= .84), reverse=True) + [.56]
    gap, mid = max((a - b, (a + b) / 2) for a, b in zip(s, s[1:]))
    return mid if gap >= .04 and mid <= .8 else .74


def find(g, data, most=170):
    """The insides of the page's 0s as (x0, y0, x1, y1) fractions of the picture — [] when they are printed plain, or not told for sure."""
    from PIL import Image
    hist = (g.reduce(4) if min(g.size) >= 400 else g).histogram()
    paper = max(range(110, 256), key=lambda i: hist[i])
    cells, kinds, spots, said, n = [], [], [], [], 0
    for i, t in enumerate(data.get('text') or []):
        t = str(t).strip()
        if not _SOME.search(t) or n >= most:
            continue
        x, y, w, h = data['left'][i], data['top'][i], data['width'][i], data['height'][i]
        if h < 12 or w < 8 or w > 40 * h or h > .06 * g.height:
            continue
        n += 1
        pad = max(2, int(.15 * h))
        x0, y0, x1, y1 = max(0, x - 3), max(0, y - pad), min(g.width, x + w + 3), min(g.height, y + h + pad)
        crop = g.crop((x0, y0, x1, y1))
        low = min(_flat(crop.resize((max(1, crop.width // 2), max(1, crop.height // 2)), Image.BOX)))
        if paper - low < 60:
            continue
        lim = paper - .45 * (paper - low)
        boxes = _glyphs(crop.point(lambda v: 255 if v < lim else 0))
        if not boxes:
            continue
        tall = sorted(b[3] - b[1] for b in boxes)[int(.75 * (len(boxes) - 1))]
        span = float(paper - low)
        high, chars = [q for q in boxes if q[3] - q[1] >= .7 * tall], [c for c in t if c.isalnum() or c in '@&%$#']
        label = dict(zip(high, chars)) if len(high) == len(chars) else {}
        first = next((k for k, c in enumerate(chars) if c.isdigit()), len(chars))
        letters = {high[k] for k, c in enumerate(chars) if k < first and c.isalpha()} if label else set()        # "Q26/0713": the letters before a number
        for a, b0, b, b1 in boxes:
            gh, gw = b1 - b0, b - a
            if gh < .8 * tall or gh < 12 or not .42 <= gw / gh <= 1.0 or (a, b0, b, b1) in letters:
                continue
            cell = crop.crop((a, b0, b, b1)).resize((W, H), Image.BOX).point(lambda v: max(0, min(255, int((paper - v) * 255 / span))))
            cells.append(_flat(cell))
            kinds.append(_kind(cell))
            said.append(label.get((a, b0, b, b1), ''))
            spots.append(((x0 + a) / g.width, (y0 + b0) / g.height, (x0 + b) / g.width, (y0 + b1) / g.height))
    marks = [k for k, x in enumerate(kinds) if x == 'mark']
    if len(marks) < 4 or len(marks) < 2 * kinds.count('plain'):
        return []
    # the ones a speck or a weak print kept from being told: like the others — and more like them than like the page's 6s, 8s and 9s
    like = _likeness(cells, marks)
    like = _likeness(cells, [k for k, v in enumerate(like) if v >= .8 or kinds[k] == 'mark'])
    rival = [0.0] * len(cells)
    for d in '689':
        own = [k for k, x in enumerate(said) if x == d and like[k] < .84 and kinds[k] != 'mark']
        if own:
            rival = [max(a, b) for a, b in zip(rival, _likeness(cells, own))]
    lim = _limit(like)
    return [spots[k] for k, v in enumerate(like) if kinds[k] == 'mark' and v >= .6 or v >= lim and v > rival[k] + .02 and _waist(cells[k]) <= 1.0]


def wipe(g, spots):
    """The picture with the inside of those 0s white."""
    from PIL import Image, ImageDraw
    if not spots:
        return g
    hist = (g.convert('L').reduce(4) if min(g.size) >= 400 else g.convert('L')).histogram()
    paper = max(range(110, 256), key=lambda i: hist[i])
    # drawn four times as large and brought down: a soft edge, the ring keeps its thickness
    out = g.copy()
    for x0, y0, x1, y1 in spots:
        x0, x1, y0, y1 = x0 * g.width, x1 * g.width, y0 * g.height, y1 * g.height
        w, h = x1 - x0, y1 - y0
        box = (int(x0), int(y0), int(x1) + 1, int(y1) + 1)
        m = Image.new('L', ((box[2] - box[0]) * 4, (box[3] - box[1]) * 4), 0)
        ImageDraw.Draw(m).ellipse([(x0 + .27 * w - box[0]) * 4, (y0 + .17 * h - box[1]) * 4, (x0 + .73 * w - box[0]) * 4, (y0 + .83 * h - box[1]) * 4], fill=255)
        out.paste(paper if out.mode == 'L' else (paper,) * 3, box[:2] + (box[2], box[3]), m.resize((box[2] - box[0], box[3] - box[1]), Image.BOX))
    return out
