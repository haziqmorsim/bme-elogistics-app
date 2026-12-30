"""BoilerMech 1D03 · Tesseract readings of a page with the place of every word, for the layout reader (invoice_layout.py).

One reading is used when it proves itself (the lines add up to the printed total, the number and the date stand at their
labels). Otherwise the same page is read again another way — larger, by columns, with the stamps' colour or the specks of a
photocopy taken out — and the readings are put together: the charges from the one that is proved, the invoice number and
the date by vote, letter by letter. Pillow and Tesseract only."""
import re

import fast_filter
import page_clock

WIDTH = 2480                 # an A4 page at 300 dpi
OUT_OF_FOCUS = .33           # _steep() of a picture whose figures should be checked against the paper


def _grey(img, width=WIDTH, exact=False):
    from PIL import Image
    g = img.convert('L')
    w = width if exact or g.width <= g.height else int(width * 1.38)
    f = w / max(1, g.width)
    if f < .98 or f > 1.02:
        f = min(f, 4.0)
        g = g.resize((max(1, int(g.width * f)), max(1, int(g.height * f))), Image.LANCZOS)
    return g


def _bands(g):
    """White letters on a coloured or black band (the heading of a table) turned dark on light."""
    from PIL import Image
    k = 8
    small = g.reduce(k)
    dark = small.filter(fast_filter.MedianFilter(3)).point(lambda v: 255 if v < 140 else 0).filter(fast_filter.MaxFilter(3))
    if dark.histogram()[255] < .002 * dark.width * dark.height:
        return g
    w, h = dark.size
    px = dark.load()
    # rows of the small picture with a long dark run; neighbouring rows with the same run are one band
    runs = []
    for y in range(h):
        x = 0
        while x < w:
            if px[x, y]:
                x0, miss = x, 0
                while x < w and (px[x, y] or miss < 3):
                    miss = 0 if px[x, y] else miss + 1
                    x += 1
                if x - miss - x0 >= .12 * w:
                    runs.append((y, x0, x - miss))
            x += 1
    boxes = []
    for y, a, b in runs:
        for q in boxes:
            if y - q[3] <= 1 and min(b, q[2]) - max(a, q[0]) >= .7 * min(b - a, q[2] - q[0]):
                q[0], q[2], q[3] = min(q[0], a), max(q[2], b), y
                break
        else:
            boxes.append([a, y, b, y])
    out = None
    for a, y0, b, y1 in boxes:
        if y1 - y0 + 1 < 2 or y1 - y0 > .16 * h:                      # a ruled line, or a dark picture
            continue
        # paint, or a line of bold letters? Between white letters the paint is even; between black ones there is paper
        core = g.crop((a * k, y0 * k, min(g.width, (b + 1) * k), min(g.height, (y1 + 1) * k)))
        hist, acc, ink = core.histogram(), 0, 0
        for ink, c in enumerate(hist):
            acc += c
            if acc >= .25 * core.width * core.height:
                break
        v = _values(core.reduce((16, 4)))
        if sum(x <= ink + 30 for x in v) < .3 * len(v):
            continue
        if not _painted(core):
            continue
        X0, X1 = max(0, (a - 1) * k), min(g.width, (b + 2) * k)
        Y0, Y1 = max(0, (y0 - 2) * k), min(g.height, (y1 + 3) * k)
        part = g.crop((X0, Y0, X1, Y1))
        H = part.height
        # upright strips: the band of a page fed a little crooked lies higher on one side than on the other
        n = max(1, round(part.width / 170))
        for t in range(n):
            x0, x1 = part.width * t // n, part.width * (t + 1) // n
            tile = part.crop((x0, 0, x1, H))
            v = _values(tile.resize((9, H), Image.BOX))
            low = [sorted(v[r * 9:r * 9 + 9])[2] for r in range(H)]     # (letters cover less than two thirds of a strip's width)
            least = [min(v[r * 9:r * 9 + 9]) for r in range(H)]
            r = 0
            while r < H:
                if low[r] >= 150:
                    r += 1
                    continue
                q, miss = r, 0
                for y in range(r + 1, H):                                  # rows full of letters in between are part of the band
                    miss = 0 if low[y] < 150 else miss + 1
                    if miss > 14 or miss and least[y] > 205:                # (white: the band ends here)
                        break
                    if not miss:
                        q = y
                # its paint row by row, the letters left out; where it changes and stays changed another band begins
                paint = []
                for y in range(r, q + 1):
                    near = sorted(low[max(r, y - 9):min(q, y + 9) + 1])
                    paint.append(near[len(near) // 4])
                cuts, base = [r], paint[0]
                for y in range(r, q + 1):
                    c = paint[y - r]
                    if abs(c - base) > 12 and all(abs(paint[min(len(paint) - 1, y - r + z)] - c) <= 8 for z in range(12)):
                        if y - cuts[-1] >= 10:
                            cuts.append(y)
                        base = c
                cuts.append(q + 1)
                for c0, c1 in zip(cuts, cuts[1:]):
                    if c1 - c0 < 10:
                        continue
                    tone = sorted(paint[c0 - r:c1 - r])[(c1 - c0) // 2]
                    strip = tile.crop((0, c0, tile.width, c1))
                    left, right = 0, strip.width
                    if t in (0, n - 1):                                   # where the band begins and ends
                        c = _values(strip.resize((strip.width, 5), Image.BOX))
                        dark = [sum(c[x + strip.width * z] <= tone + 45 for z in range(5)) >= 3 for x in range(strip.width)]
                        if t == 0:
                            left = next((x for x, d in enumerate(dark) if d), 0)
                        if t == n - 1:
                            right = strip.width - next((x for x, d in enumerate(reversed(dark)) if d), 0)
                    if right - left < 8:
                        continue
                    span = max(40, 246 - tone)
                    noise = max(4, int(.12 * span))
                    band = strip.crop((left, 0, right, strip.height)).point(lambda x, p=tone + noise, z=span - noise: 255 if x <= p else max(0, 255 - int((x - p) * 255 / z)))
                    out = out or g.copy()
                    out.paste(band, (X0 + x0 + left, Y0 + c0))
                r = q + 1
    return out or g


def _steep(g):
    """How steep the edges of the letters are: about .5 on a scan, .42 on a good photo, under .33 when the picture is out of focus."""
    from PIL import ImageChops, ImageFilter
    paper, ink = _paper(g)
    q = g.filter(ImageFilter.BoxBlur(1))
    k = g.width / 2480.0
    near, far = (ImageChops.difference(q, ImageChops.offset(q, max(2, round(d * k)), 0)) for d in (5, 14))
    edge = far.point(lambda v, lim=.45 * max(20, paper - ink): 255 if v >= lim else 0)
    if edge.histogram()[255] < 2000:
        return 1.0
    power = lambda im: sum(v * v * c for v, c in enumerate(im.histogram(edge)))
    return power(near) / max(1.0, power(far))


def _focus(g, steep=None):
    """A picture out of focus with its letters' edges drawn sharper: they stand apart again and are read as letters, not as lines."""
    from PIL import ImageFilter
    e = _steep(g) if steep is None else steep
    if e < .37:
        g = g.filter(ImageFilter.UnsharpMask(max(1.0, 3.0 * g.width / 2480.0), 200 if e < .33 else 120, 0))
    g.info['steep'] = e                                                  # (twins: letters out of focus are told apart less surely)
    return g


def _painted(core):
    """Paint runs above, below and between white letters: rows that are dark and even from side to side, at the edges of the strip. The
    letters of a dark line on a blurred photo run together too, but its even rows, if any, are in the middle and the uneven ones round
    them — such a line is left as it is (it came out as white strokes)."""
    from PIL import Image
    n = max(1, round(core.width / 170))
    good = seen = 0
    for t in range(n):
        tile = core.crop((core.width * t // n, 0, core.width * (t + 1) // n, core.height))
        w = max(4, tile.width // 12)
        v = _values(tile.resize((w, tile.height), Image.BOX))
        rows = []                                                       # E: dark and even, U: dark in places, '': paper
        for r in range(tile.height):
            q = sorted(v[r * w:r * w + w])
            lo, hi = q[w // 10], q[-1 - w // 10]
            rows.append('E' if hi <= 160 and hi - lo <= 40 else 'U' if lo <= 150 else '')
        ink = [k for k, x in enumerate(rows) if x]
        if not ink:
            continue
        seen += 1
        even = [k for k, x in enumerate(rows) if x == 'E']
        if len(even) < 3:
            continue
        inside = sum(rows[k] != 'E' for k in range(even[0], even[-1] + 1))
        outside = sum(1 for k in ink if k < even[0] or k > even[-1])
        good += outside <= max(8, .25 * (ink[-1] - ink[0] + 1)) and (inside >= 4 or len(even) >= 18)
    return seen > 0 and good >= .5 * seen


def _values(img):
    return list((getattr(img, 'get_flattened_data', None) or img.getdata)())


def _paper(g):
    """(paper, ink): the grey of the paper (the commonest light tone) and of the print (the darkest hundredth of the page)."""
    h = (g.reduce(4) if min(g.size) >= 400 else g).histogram()
    n = sum(h)
    paper = max(range(110, 256), key=lambda i: h[i] + (h[i - 1] + (h[i + 1] if i < 255 else 0)) / 2)
    h = g.histogram()
    n, acc, ink = sum(h), 0, 0
    for i, c in enumerate(h):
        acc += c
        if acc >= .01 * n:
            ink = i
            break
    ink = min(ink, paper - 1)
    if paper - ink < 125 and min(g.size) >= 400:
        # a page with a few lines on it: a hundredth of it is more than its print (taken for a faded copy, its paper became as dark as ink)
        dark = _print(g, paper)
        if dark is not None and paper - dark >= 130:
            ink = dark
    return paper, ink


def _print(g, paper):
    """The grey of the print by itself: the darkest pixel of every small square of the page that has something on it (a shadow is no
    print), the middle one of them all; None when there is next to nothing."""
    from PIL import Image, ImageChops

    def pool(im, pick):                                                  # the darker (lighter) of every two by two, five times: squares of 32
        for _ in range(5 if g.width > 1500 else 4):
            w, h = im.width // 2 * 2, im.height // 2 * 2
            im = im.crop((0, 0, w, h))
            four = [ImageChops.offset(im, dx, dy).resize((w // 2, h // 2), Image.NEAREST) for dx in (0, 1) for dy in (0, 1)]
            im = pick(pick(four[0], four[1]), pick(four[2], four[3]))
        return im
    low = pool(g, ImageChops.darker)
    some = ImageChops.subtract(pool(g, ImageChops.lighter), low).point(lambda v: 255 if v >= 45 else 0)
    h = low.histogram(some)
    n, acc = sum(h), 0
    if n < 12:
        return None
    for i, c in enumerate(h):
        acc += c
        if acc >= .5 * n:
            return i


def _tone(g):
    """A faded copy with its print made black and its paper white again (a normal scan stays as it is)."""
    paper, ink = _paper(g)
    if paper - ink >= 110 and paper >= 215 or paper - ink < 14:
        return g
    k = 228.0 / (paper - ink)
    return g.point(lambda v: 0 if v <= ink else min(255, int(18 + (v - ink) * k + .5)))


def _printed_out(half, across, paper, ink):
    """The long dark runs without those that lie inside a line of print: on a blurred page the letters of a word run together, and
    their feet or their heads were taken for a ruled line and wiped out. A ruled line is thin, or as dark from end to end."""
    from PIL import ImageDraw
    from quote_pages import _runs
    if not across.getbbox():
        return across
    w, h = across.size
    tall = thick = out = None
    mask = across.tobytes()
    grey = half.tobytes()
    for y in range(h):
        row = mask[y * w:y * w + w]
        x0 = row.find(b'\xff')
        while x0 >= 0:
            x1 = x0
            while x1 < w and row[x1]:
                x1 += 1
            if x1 - x0 < .3 * w:                                        # (a word; no word is a third of the page long)
                if tall is None:
                    mid, dark = paper - .3 * (paper - ink), paper - .6 * (paper - ink)
                    tall = _runs(half.point(lambda q: 255 if q < mid else 0), 9, True).tobytes()
                    thick = _runs(half.point(lambda q: 255 if q < dark else 0), 6, True).tobytes()
                v = sorted(grey[y * w + x0:y * w + x1])
                uneven = v[int(.9 * len(v))] - v[int(.1 * len(v))] > .17 * (paper - ink)
                if uneven and tall[y * w + x0:y * w + x1].count(255) >= .4 * (x1 - x0) or thick[y * w + x0:y * w + x1].count(255) >= .7 * (x1 - x0):
                    out = out or across.copy()
                    ImageDraw.Draw(out).line((x0, y, x1 - 1, y), fill=0)
            x0 = row.find(b'\xff', x1)
    return out or across


def _broken(dark, th):
    """A ruled line a photocopier broke into dashes and dots: flat pieces one after the other at one height over a good part of the
    page. (Left in, Tesseract reads the row above it as one word: "AOTonLomytoSite".) A line of print is tall, and so is what its
    letters' tails — commas, the feet of g and p — hang on."""
    from PIL import Image, ImageChops
    from quote_pages import _runs
    fat, out = dark.filter(fast_filter.MaxFilter(3)), None
    paper = ImageChops.invert(fat)
    w, h = dark.size
    for gap, far in ((3, 14), (6, 30)):                                     # the wider the gaps, the longer the line must be
        closed = ImageChops.invert(_runs(paper, th * gap, False))           # gaps shorter than that filled
        long_ = _runs(closed, th * far, False)
        box = long_.getbbox()
        if not box:
            continue
        thin = ImageChops.subtract(long_, _runs(closed, 9, True).filter(fast_filter.MaxFilter(5)))
        piece = ImageChops.multiply(thin, fat)
        whole, flat, ink = long_.tobytes(), thin.tobytes(), bytearray(piece.tobytes())
        for y in range(box[1], box[3]):
            x0 = whole.find(b'\xff', y * w, y * w + w)
            while x0 >= 0:
                x1 = whole.find(b'\x00', x0, y * w + w)
                x1 = y * w + w if x1 < 0 else x1
                if flat.count(255, x0, x1) < .3 * (x1 - x0):                  # nearly all of it is a line of letters: these are their tails
                    ink[x0:x1] = bytes(x1 - x0)
                x0 = whole.find(b'\xff', x1, y * w + w)
        piece = Image.frombytes('L', (w, h), bytes(ink))
        out = piece if out is None else ImageChops.lighter(out, piece)
    return out if out is not None and out.getbbox() else None


def _rulings(g):
    """The ruled lines of a table turned white (found at half the size; the letters stay as they are). Faint hairlines too —
    left in, Tesseract takes the row above a line for part of a drawing and loses it."""
    from PIL import Image, ImageChops
    from quote_pages import _runs, _box_sides
    half = g.reduce(2)
    dark = half.point(lambda v: 255 if v < 165 else 0)
    th = max(9, int(half.width / 120))
    tall = max(th * 3, int(half.height * .03))
    paper, ink = _paper(half)
    across = _printed_out(half, _runs(dark, th * 6, False), paper, ink)
    down = _runs(dark, tall, True)
    lines = ImageChops.lighter(across, down)
    if paper >= 200:
        # nearly as light as the paper: a line only when it is thin (letters run together on a blurred page are not)
        faint = half.point(lambda v, lim=min(paper - 26, 222): 255 if v < lim else 0)
        for wide, long in ((True, th * 9), (False, tall)):
            run = _runs(faint, long, not wide)
            if wide:
                run = _printed_out(half, run, paper, ink)
            if run.getbbox():
                thick = _runs(run, 6, wide)
                lines = ImageChops.lighter(lines, ImageChops.subtract(run, thick.filter(fast_filter.MaxFilter(5))))
    broken = _broken(dark, th)
    if broken is not None:
        lines = ImageChops.lighter(lines, broken)
    if not lines.getbbox():
        return g
    try:
        lines = ImageChops.lighter(lines, _box_sides(dark, across.filter(fast_filter.MaxFilter(3)), th * 8))
    except Exception:  # noqa: BLE001
        pass
    lines = lines.filter(fast_filter.MaxFilter(3)).resize(g.size, Image.NEAREST)
    return Image.composite(Image.new('L', g.size, 255), g, lines)


def _clean(g):
    """White-on-colour headings turned dark on light, the table's ruled lines and dot leaders turned white."""
    import quote_pages as QP
    for f in (_tone, _bands, QP._try_erase_leaders, _rulings):
        try:
            g = f(g)
        except Exception:  # noqa: BLE001 — the picture as it is
            pass
    return g


def _data(img, config, timeout=60):
    import pytesseract
    return pytesseract.image_to_data(img, config=config, lang='eng', output_type=pytesseract.Output.DICT, timeout=timeout)


_SMALL = {'to', 'of', 'at', 'by', 'in', 'on', 'or', 'as', 'no', 'x', '-', '&', '/', '10', '20', '40', '1', '2', '3', '5', '30', '50', 'Ton', 'ton', 'TON', 'ft'}


def _second_try(pic, data, most=8):
    """Pieces of a line Tesseract made nothing of though the rest of the line is clear ("Ocean Freight - 40HC  /cntr  PAS CYA OV 0}" for
    a plain 2,315.00) read again on their own, two ways: what both say is put in their place. data is changed and given back."""
    from PIL import Image, ImageOps
    import page_words as PW
    import pytesseract
    n = len(data.get('text') or [])
    lines = {}
    for i in range(n):
        if str(data['text'][i]).strip():
            lines.setdefault((data['block_num'][i], data['par_num'][i], data['line_num'][i]), []).append(i)
    glued = re.compile(r"(?=.*[a-z])[A-Za-z0-9&'/-]{11,}")                 # "AOTonLomytoSite": its spaces lost

    def conf(i):
        t = str(data['text'][i]).strip()
        return min(float(data['conf'][i]), 40.0) if glued.fullmatch(t) and float(data['conf'][i]) < 80 and not PW._known(t) else float(data['conf'][i])
    runs = []
    for ids in lines.values():
        good = [i for i in ids if conf(i) >= 80 and len(str(data['text'][i]).strip()) >= 2]
        if len(good) < 2 or len(good) < .4 * len(ids):
            continue
        h = sorted(data['height'][i] for i in good)[len(good) // 2]
        mid = sorted(data['top'][i] + data['height'][i] / 2 for i in good)[len(good) // 2]
        run = []
        for i in ids + [None]:
            bad = i is not None and conf(i) < 50 and .5 * h <= data['height'][i] <= 2.2 * h and abs(data['top'][i] + data['height'][i] / 2 - mid) < 1.6 * h
            near = run and i is not None and data['left'][i] - (data['left'][run[-1]] + data['width'][run[-1]]) < 1.5 * h
            if bad and (not run or near):
                run.append(i)
                continue
            if run and sum(data['width'][j] for j in run) >= 1.6 * h:
                runs.append((run, h, mid))
            run = [i] if bad else []
    ends = [(min(data['left'][i] for i in run), max(data['left'][i] + data['width'][i] for i in run)) for run, _h, _m in runs[:most]]

    def look(x0, x1, h, mid, to):
        crop = pic.crop((max(0, x0 - int(.5 * h)), max(0, int(mid - 1.05 * h)), min(pic.width, x1 + int(.5 * h)), min(pic.height, int(mid + 1.05 * h))))
        f = to / max(1.0, h)
        im = ImageOps.expand(crop.resize((max(1, int(crop.width * f)), max(1, int(crop.height * f))), Image.LANCZOS), 20, 255)
        return re.sub(r'\s+', ' ', pytesseract.image_to_string(im, config='--psm 7 --oem 1', lang='eng', timeout=8)).strip()
    import side_by_side
    tries = side_by_side.run([lambda a=a, r=r, to=to: look(a[0], a[1], r[1], r[2], to) for a, r in zip(ends, runs) for to in (44.0, 33.0)])      # 1D44
    for n_, (run, h, mid) in enumerate(runs[:most]):
        x0, x1 = ends[n_]
        said = []
        for ok, t in tries[2 * n_:2 * n_ + 2]:
            if not ok:
                break
            said.append(t)
        fine = lambda t: len(re.sub(r'\W', '', t)) >= 2 and re.fullmatch(r"[\w .,/&()'%+:-]+", t)
        took = said[0] if len(said) == 2 and said[0] == said[1] and fine(said[0]) else ''
        if not took and said:                                              # words: the look with the most real words in it, when they are many more than before
            real = lambda t: sum(len(w) for w in t.split() if PW._known(w) or w in _SMALL) / max(1, len(re.sub(r'\s', '', t)))
            t = max(said, key=real)
            if fine(t) and re.search(r'[A-Za-z]{3}', t) and real(t) >= .6 and real(t) >= real(' '.join(str(data['text'][i]) for i in run)) + .3:
                took = t
        if not took:
            continue
        ws, at = took.split(' '), 0
        for k, w in enumerate(ws):
            left = x0 + int((x1 - x0) * at / max(1, len(took)))
            wide = max(1, int((x1 - x0) * len(w) / max(1, len(took))))
            at += len(w) + 1
            new = {'text': w, 'conf': 80, 'left': left, 'width': wide, 'top': int(mid - h / 2), 'height': int(h)}
            if k < len(run):
                for q, v in new.items():
                    data[q][run[k]] = v
            else:
                for q in data:
                    data[q].append(new.get(q, data[q][run[0]]))
        for i in run[len(ws):]:
            data['text'][i] = ''
    return data


def _plain_zeros(pic, cfg, data, keep):
    """(picture, reading): on a page whose 0s have a stroke or a dot through them (page_zeros) that is painted out and the page read
    again. The places are kept for the page's other pictures."""
    if keep is None or 'zeros' in keep:
        return pic, data
    try:
        import page_zeros
        keep['zeros'] = page_zeros.find(pic, data)
        if keep['zeros']:
            pic = page_zeros.wipe(pic, keep['zeros'])
            data = _data(pic, cfg)
    except Exception:  # noqa: BLE001 — the page as it was read
        keep['zeros'] = []
    return pic, data


def _wiped(pic, keep):
    """A picture of the same page made after its 0s were found."""
    if pic is None or not (keep or {}).get('zeros'):
        return pic
    import page_zeros
    return page_zeros.wipe(pic, keep['zeros'])


def coloured(img, few=False):
    """Marker, stamps or handwriting in colour on the page."""
    if img.mode != 'RGB':
        return False
    s = img.resize((300, max(1, int(300 * img.height / img.width)))).convert('HSV')
    _, sat, val = s.split()
    from PIL import ImageChops
    m = ImageChops.multiply(sat.point(lambda v: 255 if v > 70 else 0), val.point(lambda v: 255 if v > 60 else 0))
    return m.histogram()[255] >= .002 * s.width * s.height or not few and _over_print(img) is not None


def _tints(img):
    """(the lightest, the darkest of the three colours of every point, the tint of the paper itself)"""
    from PIL import ImageChops
    r, g, b = img.split()
    top, low = ImageChops.lighter(ImageChops.lighter(r, g), b), ImageChops.darker(ImageChops.darker(r, g), b)
    h = ImageChops.subtract(top, low).histogram()
    return top, low, max(range(90), key=lambda v: h[v])


def _over_print(img):
    """1D45 · where a small stamp or a stroke of a pen, in colour, lies over the black print or round it (a coloured word in a line of its own does not):
    a picture of these points, smaller than the page; None when there is none."""
    return _marked(img)[0]


def _marked(img):
    """(these points, those of them that are the dark line of a pen or a stamp and not the light stripe of a marker, every point with some colour)"""
    seen = getattr(img, 'info', {}).get('bm_over_print')                      # (asked for more than once while a page is read)
    if seen and seen[0] == id(img):
        return seen[1]
    img.info['bm_over_print'] = (id(img), _over_print_of(img))
    return img.info['bm_over_print'][1]


def _over_print_of(img):
    from PIL import Image, ImageChops, ImageFilter
    k = max(1, round(img.width / 700))
    s = img.reduce(k) if k > 1 else img
    top, low, paper = _tints(s)
    t2, l2, _ = _tints(s.filter(ImageFilter.BoxBlur(1)))                      # (the red and blue edges a scanner gives a black letter come to grey)
    ink = ImageChops.multiply(ImageChops.multiply(ImageChops.subtract(top, low).point(lambda v: 255 if v > 38 + paper else 0), ImageChops.subtract(t2, l2).point(lambda v: 255 if v > 20 + paper else 0)),
                              top.point(lambda v: 255 if v > 90 else 0))
    n = ink.histogram()[255]
    if not 40 <= n <= .04 * s.width * s.height:
        return None, None, None
    ground = s.convert('L').reduce(8).filter(fast_filter.MaxFilter(5)).resize(s.size, Image.BILINEAR)
    black = ImageChops.multiply(ImageChops.subtract(ground, top).point(lambda v: 255 if v > 55 else 0), ImageChops.invert(ink))      # dark against the paper beside it
    marks = _strokes(ink.filter(fast_filter.MaxFilter(5)))
    if len(marks) > 900:
        return None, None, None
    inside = lambda b: black.crop((b[0] + 2, b[1] + 2, b[2] - 2, b[3] - 2)).histogram()[255] if b[2] - b[0] > 5 and b[3] - b[1] > 5 else 0      # noqa: E731
    mine = [m for m in marks if inside(m[0]) >= 14]                           # black print inside a ring, under a line, in the frame of a stamp
    if not mine:
        return None, None, None
    rest, grown = [m for m in marks if not any(m is q for q in mine)], True
    while grown:                                                              # … and the rest of the same mark: the words of the stamp
        close = [m for m in rest if any(m[0][0] < q[0][2] + 8 and q[0][0] < m[0][2] + 8 and m[0][1] < q[0][3] + 8 and q[0][1] < m[0][3] + 8 for q in mine)]
        grown, mine, rest = bool(close), mine + close, [m for m in rest if not any(m is q for q in close)]
    out = bytearray(s.width * s.height)
    for _, runs in mine:
        for a, b in runs:
            out[a:b] = b'\xff' * (b - a)
    m = ImageChops.multiply(Image.frombytes('L', s.size, bytes(out)), ink)
    if m.histogram()[255] < 30:
        return None, None, None
    return m, ImageChops.multiply(m, ImageChops.subtract(ground, s.convert('L')).point(lambda v: 255 if v > 55 else 0)), ImageChops.subtract(top, low).point(lambda v: 255 if v > 14 + paper else 0)


def _strokes(m):
    """[((x0, y0, x1, y1), [(from, to), …] in the bytes of the picture)] of the parts of a black and white picture that hang together."""
    w, home, prev, runs = m.width, [], [], []

    def root(i):
        while home[i] != i:
            i = home[i]
        return i
    for r in re.finditer(rb'\xff+', m.tobytes()):
        a, b = r.span()
        while a < b:                                                          # (a run does not go on in the next row)
            e = min(b, (a // w + 1) * w)
            runs.append((a, e))
            a = e
    row, at = [], -1
    for i, (a, b) in enumerate(runs):
        home.append(i)
        y, x0, x1 = a // w, a % w, a % w + b - a
        if y != at:
            prev, row, at = (row if y == at + 1 else []), [], y
        for j, u0, u1 in prev:
            if u0 <= x1 and x0 <= u1:
                p, q = root(i), root(j)
                if p != q:
                    home[max(p, q)] = min(p, q)
        row.append((i, x0, x1))
    parts = {}
    for i, (a, b) in enumerate(runs):
        r = root(i)
        home[i] = r
        parts.setdefault(r, []).append((a, b))
    return [((min(a % w for a, _ in q), q[0][0] // w, max(a % w + b - a for a, b in q), q[-1][0] // w + 1), q) for q in parts.values()]


def _pen_off(img):
    """The page without them: what is black under a stroke stays."""
    from PIL import Image, ImageChops
    m = _over_print(img)
    if m is None:
        return None
    region = m.filter(fast_filter.MaxFilter(5)).resize(img.size, Image.NEAREST)
    top, low, paper = _tints(img)
    tint = ImageChops.subtract(top, low)
    ink = ImageChops.multiply(tint.point(lambda v: 255 if v > 26 + paper else 0), top.point(lambda v: 255 if v > 112 else 0))
    edge = ImageChops.multiply(ImageChops.multiply(tint.point(lambda v: 255 if v > 8 + paper else 0), top.point(lambda v: 255 if v > 92 else 0)), ink.filter(fast_filter.MaxFilter(5)))      # (paler at its edges, in the shade nearly grey)
    ink = ImageChops.lighter(ImageChops.lighter(ink, edge), top.point(lambda v: 255 if v > 150 else 0))
    # the paper around a stroke is as light as it is there: no white spots on a photo in the shade
    ground = img.convert('L').reduce(8).filter(fast_filter.MaxFilter(9)).resize(img.size, Image.BILINEAR)
    return Image.composite(Image.composite(ground, top, ink), img.convert('L'), region)


def inkless(img):
    """The page with stamps, signatures and marker in colour taken out (the black print under them stays), or None when there are none —
    or when the page itself is printed in colour. A coloured band (a table's heading) is no ink: its white letters are needed."""
    from PIL import Image, ImageChops, ImageFilter
    if img.mode != 'RGB':
        return None
    if not coloured(img, True):
        return _pen_off(img)
    # looked for at a third of the size: the coloured edges a scanner or a screen gives every black letter are red on one side and
    # blue on the other, and come to grey there; the ink of a stamp stays coloured
    third = img.reduce(3)
    r, g, b = third.split()
    top3 = ImageChops.lighter(ImageChops.lighter(r, g), b)
    low3 = ImageChops.darker(ImageChops.darker(r, g), b)
    m = ImageChops.multiply(ImageChops.subtract(top3, low3).point(lambda v: 255 if v > 30 else 0), top3.point(lambda v: 255 if v > 110 else 0))
    r, g, b = third.filter(ImageFilter.BoxBlur(1)).split()
    real = ImageChops.subtract(ImageChops.lighter(ImageChops.lighter(r, g), b), ImageChops.darker(ImageChops.darker(r, g), b)).point(lambda v: 255 if v > 26 else 0)
    m = ImageChops.multiply(m, real.filter(fast_filter.MaxFilter(3)))
    solid = m.filter(fast_filter.MinFilter(5)).filter(fast_filter.MaxFilter(7))
    strokes = m
    if solid.getbbox():
        strokes = ImageChops.subtract(m, solid)
        # a filled area dark enough to carry white letters stays; a marker's light stripe goes
        m = ImageChops.subtract(m, ImageChops.multiply(solid, top3.point(lambda v: 255 if v < 225 else 0)).filter(fast_filter.MaxFilter(5)))
    m = m.filter(fast_filter.MedianFilter(3))                             # single dots: what is left of the edges of letters
    strokes = ImageChops.multiply(strokes, m)
    n = m.histogram()[255]
    if n < 60:
        return None
    r, g, b = img.split()
    top = ImageChops.lighter(ImageChops.lighter(r, g), b)
    region = m.filter(fast_filter.MaxFilter(3)).resize(img.size, Image.NEAREST)
    # as much print in colour as in black, or more: an invoice printed in blue
    strong = 9 * sum(ImageChops.multiply(strokes, low3.point(lambda v: 255 if v < 190 else 0)).histogram()[200:])
    black = sum(ImageChops.lighter(top, region).histogram()[:165])
    if strong > 1.6 * black:
        return None
    clear = Image.composite(Image.new('L', top.size, 255), top, top.point(lambda v: 255 if v > 150 else 0))
    return Image.composite(clear, img.convert('L'), region)


def variants(img, width=None):
    """{label: (make picture, Tesseract settings)}. width: the plain picture's width in pixels (None: an A4 page at 300 dpi). On a page
    with a stamp or marker all but "with ink" read it with the colour taken out."""
    from PIL import ImageFilter, ImageOps, ImageEnhance
    W, exact = (width, True) if width else (WIDTH, False)
    whole = img
    try:
        img = inkless(whole) or whole
    except Exception:  # noqa: BLE001
        img = whole
    known = {}

    def grey(k=1.0, of=img):
        g = _grey(of, int(W * k), exact)
        if 'steep' not in known:
            try:
                known['steep'] = _steep(g)
            except Exception:  # noqa: BLE001 — as it is
                known['steep'] = 1.0
        return _focus(g, known['steep'])

    def plain():
        return _clean(grey())

    def larger():
        return _clean(grey(1.21))

    def smaller():
        return ImageOps.autocontrast(_clean(grey(.766)), cutoff=1)

    def with_ink():
        return None if img is whole else _clean(grey(1.0, whole))

    def no_specks():
        g = grey().filter(fast_filter.MedianFilter(3))
        return ImageOps.autocontrast(_clean(g), cutoff=1)

    def soft():
        return ImageEnhance.Contrast(_clean(grey()).filter(ImageFilter.GaussianBlur(1.1))).enhance(1.4)
    return {'plain': (plain, '--psm 6'), 'columns': (plain, '--psm 4'), 'larger': (larger, '--psm 6'), 'smaller': (smaller, '--psm 6'), 'sparse': (plain, '--psm 11'),
            'with ink': (with_ink, '--psm 6'), 'no specks': (no_specks, '--psm 6'), 'soft': (soft, '--psm 6')}


def words(img, name, keep=None, raw=None):
    """The rows of one reading of the picture, in points of an A4-wide page ([] when this way does not apply). raw (a list) gets the
    reading's words as Tesseract gave them."""
    import page_cells
    ways = (keep or {}).get('ways') or variants(img)
    if keep is not None:
        keep['ways'] = ways
    make, cfg = ways[name]
    pic = (keep or {}).get(make.__name__)
    if pic is None:
        pic = _wiped(make(), keep)
        if keep is not None:
            keep[make.__name__] = pic
    if pic is None:
        return []
    pic, d = _plain_zeros(pic, cfg, _data(pic, cfg), keep)
    if name in ('plain', 'soft'):
        try:
            d = _second_try(pic, d)
        except Exception:  # noqa: BLE001 — as it was read
            pass
    if keep is not None:
        keep[make.__name__] = pic
    k = pic.width / (595.0 if pic.width <= pic.height else 842.0)
    if raw is not None:
        import page_words as PW
        raw.append(PW.of(d, k))
    return page_cells.from_ocr(d, k)


def page_words(img, page_width=595.0, width=None, most=3, seconds=60.0):
    """(words, unsure, readings) — the words of a page as several readings of it agree on them (page_words.agree), in points of
    a page page_width wide. Two readings more when figures are still unsure after the first `most`; none is begun after `seconds`, nor
    after the second when it would take the page over its time (page_clock)."""
    import time
    import page_words as PW
    import side_by_side
    t0, keep, got, lines = time.time(), {}, [], []
    room = page_clock.target() - 1.5 - min(3.0, page_clock.spent())
    ways = ['plain', 'larger', 'columns', 'soft', 'smaller']
    make = variants(img, width)
    if coloured(img):
        ways.insert(2, 'with ink')

    def one(name):
        fn, cfg = make[name]
        pic = keep.get(fn.__name__)
        if pic is None:
            pic = keep[fn.__name__] = _wiped(fn(), keep)
        if pic is None:
            return None
        pic, data = _plain_zeros(pic, cfg, _data(pic, cfg), keep)
        keep[fn.__name__] = pic
        if name in ('plain', 'larger'):
            data = _second_try(pic, data)
        return PW.of(data, pic.width / page_width)
    ahead = {}
    for at, name in enumerate(ways):
        if name not in ahead:
            # 1D44: after the first one (it says how the page's 0s are printed) the next two side by side, when a processor is free
            pair = ways[at:at + 2] if len(got) == 1 and most >= 3 and side_by_side.free() else [name]
            ahead.update(zip(pair, side_by_side.run([lambda n=n: one(n) for n in pair])))
        ok, read = ahead[name]
        if not ok or read is None:                                       # a reading that took too long, or none of this kind: the next one
            continue
        ws, ln = read
        if ws:
            got.append(ws)
            lines.append(ln)
        if at + 1 < len(ways) and ways[at + 1] in ahead:
            continue                                                     # read already
        n = len(got)
        if n >= most + 2 or time.time() - t0 > seconds and n or n >= 2 and (time.time() - t0) * (n + 1) / n > room:
            break
        if n >= most:
            _, unsure = PW.agree([PW.level(w, 0.0) for w in got])
            if not unsure:
                break
    if not got:
        return [], [], 0
    m = PW.slope_of(lines)
    words, unsure = PW.agree([PW.level(w, m) for w in got])
    unsure, odd, same = _by_digits(keep.get('plain'), words, unsure, page_width, m)
    if unsure and time.time() - t0 < seconds:
        words, unsure = _closer(_wiped(_focus(_grey(img, width or WIDTH, bool(width))), keep), words, unsure, page_width, m, odd)
    if same:
        unsure = _same_print(words, unsure, same)

    def whole():
        if 'the page' not in keep:
            keep['the page'] = _grey(img, width or WIDTH, bool(width))
        return keep['the page']
    if time.time() - t0 < seconds:
        try:
            words = _head_again([keep.get('plain'), whole()], words, page_width, m)
        except Exception:  # noqa: BLE001 — as it was read
            pass
        try:                                                                   # 1D45: the cells of a haulier's list that no reading had right
            import lorry_look
            words, unsure = lorry_look.again(words, unsure, lambda: (keep.get('plain'), whole()), page_width, m, time.time() + max(3.5, min(6.0, room + 2.0 - (time.time() - t0))))
        except Exception:  # noqa: BLE001 — as it was read
            pass
    try:
        unsure = _crossed_out(img, words, unsure, page_width, m, whole())
    except Exception:  # noqa: BLE001 — a help only
        pass
    return words, unsure, len(got)


def _lined(grey, words, page_width, slope):
    """The figures with a line through them, whatever its colour (the crease of a folded page, too): dark without a gap over most of the figure, between the top
    and the foot of its digits. Digits themselves are never dark over more than one of them."""
    from PIL import Image, ImageChops
    paper, ink = _paper(grey)
    k, limit = grey.width / page_width, paper - .3 * (paper - ink)
    tall = sorted(w[3] - w[1] for w in words)
    tall = min(14.0, tall[len(tall) // 2]) if tall else 8.0
    out = []
    for w in words:
        if not re.search(r'\d[\d,.]*\d', w[4]) or w[2] - w[0] < 11:
            continue
        h, wide = max(.8 * tall, min(1.5 * tall, w[3] - w[1])), w[2] - w[0]
        y = (w[1] + w[3]) / 2 + slope * (w[0] + w[2]) / 2
        x0 = w[0] + _figure_at(w, h, wide)
        box = tuple(int(round(v * k)) for v in (x0 - .12 * h, y - .36 * h, w[2] + .12 * h, y + .36 * h))
        if box[2] - box[0] < 12 or box[3] - box[1] < 6 or box[0] < 0 or box[2] > grey.width:
            continue
        c = grey.crop(box).point(lambda v: 255 if v < limit else 0)
        c = ImageChops.lighter(c, ImageChops.offset(c, 0, 1))                  # (a thin line leans a little)
        need = int(max(.74 * (w[2] - x0), min(2.2 * h, .9 * (w[2] - x0))) * k)
        run = re.compile(rb'\xff{%d}' % need)
        for s in (0, .02, -.02, .04, -.04, .065, -.065):
            t = slope + s
            b = c.transform(c.size, Image.AFFINE, (1, 0, 0, t, 1, -t * c.width / 2)).tobytes()
            if any(run.search(b, i * c.width, (i + 1) * c.width) for i in range(1, c.height - 1)):
                out.append(w)
                break
    return out


def _figure_at(w, h, wide):
    """How far into a word its figure begins: "RM905.00", or a box that takes in the RM its text does not have."""
    cur = re.match(r'(?i)(?:RM|MYR)\W?(?=\d)', w[4])
    return wide * 1.35 * cur.end() / len(w[4]) if cur else wide - .7 * h * len(w[4]) if wide > .9 * h * len(w[4]) else 0


def _crossed_out(img, words, unsure, page_width, slope, grey=None):
    """1D45 · a figure with a stroke of a pen (or a stamp), in colour, over it is one to be checked: the stroke itself was taken out before the page was read, and
    a piece of a digit with it."""
    from PIL import Image
    _, mark, wash = _marked(img) if img.mode == 'RGB' and coloured(img) else (None, None, None)
    out = list(unsure)
    for w in _lined(grey, words, page_width, slope) if grey is not None else ():
        if not any(u[0] == w[4] and abs(u[2] - w[0]) < 4 and abs(u[3] - w[1]) < w[3] - w[1] for u in out):
            out.append((w[4], {w[4]: 1.0}, w[0], w[1], w[2], w[3]))
    if mark is None:
        return out
    k = mark.width / page_width
    tall = sorted(w[3] - w[1] for w in words)
    tall = min(14.0, tall[len(tall) // 2]) if tall else 8.0
    for w in words:
        if not re.search(r'\d[\d,.]*\d', w[4]) or w[2] - w[0] < 8:
            continue
        h, wide, y = max(tall, w[3] - w[1]), w[2] - w[0], (w[1] + w[3]) / 2 + slope * (w[0] + w[2]) / 2
        box = tuple(int(round(v * k)) for v in (w[0] + max(.08 * wide, _figure_at(w, h, wide)), y - .58 * h, w[2] - .08 * wide, y + .58 * h))      # (the line can begin at the figure)
        if box[2] - box[0] < 6 or box[3] - box[1] < 2:
            continue
        c = mark.crop(box)
        if wash.crop(box).histogram()[255] > .5 * c.width * c.height:          # a marker's stripe: nothing is crossed out
            continue
        c = [i for i, v in enumerate(c.resize((c.width, 1), Image.BOX).tobytes()) if v]
        gap = max(3.0, .85 * h * k)                                            # (no colour where the stroke runs over a black one)
        through = len(c) >= .4 * (box[2] - box[0]) and c[0] <= gap and box[2] - box[0] - c[-1] <= gap + 1 and all(b - a <= gap for a, b in zip(c, c[1:]))
        core = mark.crop((box[0], int(round((y - .36 * h) * k)), box[2], int(round((y + .36 * h) * k))))
        if (through or core.histogram()[255] >= max(5, .035 * core.width * core.height)) and not any(u[0] == w[4] and abs(u[2] - w[0]) < 4 and abs(u[3] - w[1]) < h for u in out):
            out.append((w[4], {w[4]: 1.0}, w[0], w[1], w[2], w[3]))
    return out


_ASKS = re.compile(r'(?i)(?<![A-Za-z])(?:(?:quotation|quote|qtn|our\s+ref(?:erence)?|ref(?:erence)?)(?![A-Za-z])(?:\s*(?:n[o0]|number|ref|#)(?![A-Za-z])\.?)?|d[ao]te[d]?(?![A-Za-z]))')
_REF = re.compile(r'(?<![A-Za-z0-9/-])(?:[A-Z]{1,6}[-/]?(?:[A-Z0-9]+[-/_])*[A-Z]{0,3}\d{3,}[A-Z0-9/_-]*|\d{4,}(?:[-/][A-Z0-9]+)*)(?![A-Za-z0-9])')


def _now(day):
    """A date a quotation at hand can have: of the last thirteen months, not months ahead ("22-Dec-2024", its 6 under a stamp, is looked at again)."""
    import datetime
    try:
        d = datetime.date.fromisoformat(day or '')
    except ValueError:
        return False
    return -400 <= (d - datetime.date.today()).days <= 62


def _middle(values):
    """1D45 · "OLT26-M027", "OLT26-m027", "OLT26-lM027", "OLT26-Mo027": the reading all the others are nearest to, when it was seen twice and none of them is more
    than two letters away; else ''."""
    from collections import Counter
    n = Counter(v.upper() for v in values)
    if not n:
        return ''
    far = {a: sum(_distance(a, b, 6) * k for b, k in n.items()) for a in n}
    best = min(n, key=lambda a: (far[a], -n[a]))
    return best if n[best] >= 2 and all(_distance(best, b, 6) <= 2 for b in n) and all(far[a] > far[best] for a in n if a != best) else ''


def _head_again(pics, words, page_width, slope):
    """The quotation's number or its date, asked for by a label but not read beside it (a stamp lies over it, the edge of the page is
    bent): that piece of the line once more on its own; what two looks say is put there."""
    from collections import Counter
    import quote_text_read as Q
    g = next((p for p in pics if p is not None), None)
    if g is None or not words:
        return words
    k = g.width / page_width
    hs = sorted(w[3] - w[1] for w in words)
    typ = hs[len(hs) // 2]
    rows = []
    for w in sorted(words, key=lambda w: (w[1] + w[3]) / 2):
        y = (w[1] + w[3]) / 2
        if y > .42 * g.height / k:
            break
        if rows and y - rows[-1][0] <= .55 * typ:
            rows[-1][1].append(w)
        else:
            rows.append([y, [w]])
    asked = {}
    for y, ws in rows:
        ws.sort(key=lambda w: w[0])
        text, at = '', []
        for w in ws:
            at.append(len(text))
            text += w[4] + ' '
        ms = list(_ASKS.finditer(text))
        for n, m in enumerate(ms):
            kind = 'date' if m.group(0).lower().startswith('d') else 'no'
            end = ms[n + 1].start() if n + 1 < len(ms) else len(text)
            rest = text[m.end():end]
            if kind == 'no' and not re.search(r'[A-Za-z0-9]', rest) and (re.fullmatch(r'(?i)quotation|quote', m.group(0).strip()) and (m.group(0).isupper() or len(ws) == 1) or len(m.group(0)) < 5):
                continue                                                # the heading of the page
            good = _now(Q.iso_date(rest)) if kind == 'date' else _REF.search(rest)
            asked.setdefault(kind, []).append((bool(good), y, ws, at, m, end))
    out = list(words)
    for kind, seen in asked.items():
        if any(s[0] for s in seen):
            continue
        for _, y, ws, at, m, end in seen[:2]:
            mine = [w for w, a in zip(ws, at) if m.start() <= a < end]
            if not mine:
                continue
            after = [w for w, a in zip(ws, at) if a >= end]
            h = max(4.5, min(typ, 14.0))
            x0, x1 = mine[0][0] - .4 * h, (after[0][0] - .4 * h if after else page_width - 3)
            said = []
            for pic in pics:
                if pic is None:
                    continue
                z = pic.width / page_width
                yy = (y + slope * (x0 + x1) / 2) * z
                crop = pic.crop((max(0, int(x0 * z)), max(0, int(yy - 1.05 * h * z)), min(pic.width, int(x1 * z)), min(pic.height, int(yy + 1.05 * h * z))))
                for t in _looks(crop, h * z, True):
                    a = _ASKS.search(t)
                    t = t[a.end():] if a else t
                    if kind == 'date':
                        d = Q.iso_date(t)
                        v = (d, re.sub(r'^\W+', '', t).strip()) if _now(d) else None
                    else:
                        r = list(_REF.finditer(re.sub(r'(?<=[a-z])(?=[A-Z]{1,6}[-/]?\d)', ' ', t)))
                        whole = re.search(r'(?<![A-Za-z0-9/-])[A-Z]{1,6}\d{0,6}[-/](?:[A-Za-z0-9]+[-/_])*[A-Za-z]{0,4}\d{2,}(?![A-Za-z0-9/-])', t)      # "OLT26-lM027" is one number, not its end
                        r = [whole] if whole and (not r or r[-1].start() >= whole.start()) else r
                        v = (r[-1].group(0), r[-1].group(0)) if r and not Q.iso_date(r[-1].group(0)) else None
                    if v:
                        said.append(v)
            if not said:
                continue
            tally = Counter(v[0] for v in said).most_common(2)
            best, n = tally[0]
            near = _middle([v[0] for v in said]) if kind == 'no' and (n < 2 or len(tally) > 1 and n < 2 * tally[1][1]) else ''
            if not near and (n < 2 or len(tally) > 1 and n < 2 * tally[1][1]):
                continue
            value = near or next(v[1] for v in said if v[0] == best)
            label = m.group(0).strip() + ' :'
            new, x = [], mine[0][0]
            for t in (label + ' ' + value).split(' '):
                wide = .55 * h * len(t)
                new.append((x, mine[0][1], x + wide, mine[0][3], t, 62.0))
                x += wide + .3 * h
            out = [w for w in out if w not in mine] + new
            break
    return out


def _same_print(words, unsure, same, every=False):
    """An amount with a 6 or an 8 that cannot be told from the page's zeros (a typewriter's 0 with its dot, out of focus: every reading
    says "35.60"): the rounder amount is taken, and it is said to be checked with what the readings say. same: place of the word → digits.
    every: all such figures but the first of a number, not only those at its end (tried against the printed total)."""
    out = list(unsure)
    for n, w in enumerate(words):
        at = same.get((round(w[0], 2), round(w[1], 2)))
        m = re.fullmatch(r'((?:RM|MYR|USD|SGD)?)(\d{1,3}(?:,?\d{3})*\.\d{2,3})', w[4]) if at else None
        if not m:
            continue
        t, first, steps = w[4], len(m.group(1)), []
        now = list(t)
        for i in range(len(t) - 1, first, -1):                          # from the right: only while everything after it is 0
            if not now[i].isdigit() or now[i] == '0':
                continue
            if at.get(i) != '0':
                if every:
                    continue
                break
            now[i] = '0'
            steps.append(''.join(now))
        if not steps:
            continue
        x = steps[-1]
        words[n] = w[:4] + (x, min(w[5], 60.0))
        out = [u for u in out if not (u[2] < w[2] and w[0] < u[4] and u[3] < w[3] and w[1] < u[5])]
        out.append((x, dict([(x, 1.6), (t, 1.5)] + [(q, 1.2) for q in steps[:-1]]), w[0], w[1], w[2], w[3]))
    return out


def _by_digits(pic, words, unsure, page_width, slope):
    """1D03: a figure all the readings take for the same can still be wrong — every digit is compared with the page's own (page_digits.py);
    one that looks like another digit makes its figure unsure, with the other reading of it as a candidate."""
    clear, same = {}, {}
    if pic is None:
        return unsure, clear, same
    # "$10.00", "B10.00" where no dollar is printed: the sign is a 5 or an 8 — the page's own digits tell which
    if not any(re.search(r'USD|SGD|US\$|S\$', w[4]) for w in words):
        for n, w in enumerate(words):
            m = re.fullmatch(r'((?:RM|MYR)?)([$\u00a7&SB])(\d{0,2}(?:,?\d{3})*\.\d{2})', w[4])
            if m and re.search(r'\d', m.group(3)[:-3]):
                words[n] = w[:4] + (m.group(1) + '?' + m.group(3), max(w[5], 56.0))
    try:
        import page_digits
        d = page_digits.Digits(pic, words, pic.width / page_width, slope)
        odd = d.check()
        same = {(round(words[i][0], 2), round(words[i][1], 2)): v for i, v in d.same.items()}
        sure = set(d.sure)
    except Exception:  # noqa: BLE001
        return unsure, clear, same
    try:
        for i, alt in d.count().items():                                # a digit read twice, or left out, by every reading
            w = words[i]
            odd = [(k, ds) for k, ds in odd if k != i]
            same.pop((round(w[0], 2), round(w[1], 2)), None)
            unsure = [u for u in unsure if not (u[2] < w[2] and w[0] < u[4] and u[3] < w[3] and w[1] < u[5])]
            unsure.append((w[4], {w[4]: 1.2, alt: 2.4}, w[0], w[1], w[2], w[3]))
            clear[(round(w[0], 2), round(w[1], 2))] = alt
    except Exception:  # noqa: BLE001
        pass
    for i, w in enumerate(words):
        if '?' in w[4] and re.fullmatch(r'(?:RM|MYR)?\?[\d,]*\.\d{2}', w[4]):
            at, d, by = next(((a, o, v) for k, ds in odd if k == i for a, o, v in ds if w[4][a] == '?'), (w[4].index('?'), '5', 0.0))
            words[i] = w[:4] + (w[4].replace('?', d), w[5])
            if by < .12:
                unsure.append((words[i][4], {w[4].replace('?', q): 1.0 for q in dict.fromkeys((d, '5', '8'))}, w[0], w[1], w[2], w[3]))
            odd = [(k, [x for x in ds if x[0] != at]) if k == i else (k, ds) for k, ds in odd]
    for i, ds in [(i, ds) for i, ds in odd if ds]:
        w = words[i]
        t = w[4]
        told = [x for x in ds if (i, x[0]) in sure]
        alt = ''.join(next((o for at, o, _ in told or ds if at == n), ch) for n, ch in enumerate(t))
        by = max(v for _, _, v in told or ds)
        say = .8 + min(1.6, 5.0 * by)
        for u in unsure:
            if u[2] < w[2] and w[0] < u[4] and u[3] < w[3] and w[1] < u[5]:
                u[1][alt] = u[1].get(alt, 0.0) + say
                break
        else:
            unsure.append((t, {t: 1.6, alt: say}, w[0], w[1], w[2], w[3]))
        if told:
            clear[(round(w[0], 2), round(w[1], 2))] = alt
    return unsure, clear, same


def _closer(g, words, unsure, page_width, slope, odd=None, most=24):
    """The figures the readings do not agree on, each looked at once more on its own, larger: what most looks say then stands. odd:
    figures whose print is clearly another digit's — they stay unsure unless a look sees that digit too."""
    import page_words as PW
    k, left = g.width / page_width, []
    for text, tally, x0, y0, x1, y1 in unsure:
        if most <= 0:
            left.append((text, tally, x0, y0, x1, y1))
            continue
        most -= 1
        h = max(4.5, min(y1 - y0, 14.0))
        dy = slope * (x0 + x1) / 2
        y = (y0 + y1) / 2 + dy
        # up to half way to the words beside it ("RM 4,195.50": the end of the M was read as a 4)
        row = [w for w in words if abs((w[1] + w[3]) / 2 - (y0 + y1) / 2) <= .6 * h]
        a = min([x0 - w[2] for w in row if w[2] <= x0 + .2 * h] or [9 * h])
        b = min([w[0] - x1 for w in row if w[0] >= x1 - .2 * h] or [9 * h])
        crop = g.crop((max(0, int((x0 - min(.9 * h, max(.12 * h, a / 2))) * k)), max(0, int((y - 1.0 * h) * k)), min(g.width, int((x1 + min(.9 * h, max(.12 * h, b / 2))) * k)), min(g.height, int((y + 1.0 * h) * k))))
        votes = dict(tally)
        for t in _looks(crop, h * k):
            t = PW._same(t)
            hit = next((q for q in votes if q == t), None)
            if hit is None and len(t) <= 2 * len(text) + 4:              # the look has a neighbour's letter in it: the candidate inside it
                hit = next((q for q in sorted(votes, key=len, reverse=True) if len(q) >= 3 and re.search(r'(?<![\d.,])' + re.escape(q) + r'(?![\d])', t)), None)
            if hit is not None:
                votes[hit] += PW._worth(hit, 85) if re.search(r'\d', hit) else .8
            elif t and PW._AMOUNT.fullmatch(t) and any(len(PW._digits(t)) == len(PW._digits(q)) for q in tally):
                # (a look that lost a digit, or took the end of the word before it for one — "RM 4,195.50" as 44,195.50 — is no candidate)
                votes[t] = votes.get(t, 0) + PW._worth(t, 80)
        best = max(votes, key=votes.get)
        rest = max([w for t, w in votes.items() if t != best and PW._digits(t) != PW._digits(best)] or [0])
        if best != text:
            i = [n for n, w in enumerate(words) if w[0] >= x0 - .01 and w[2] <= x1 + .01 and w[1] >= y0 - .01 and w[3] <= y1 + .01]
            if i:
                words[i[0]] = (x0, y0, x1, y1, best, 60.0)
                for n in reversed(i[1:]):
                    del words[n]
        other = (odd or {}).get((round(x0, 2), round(y0, 2)))
        if votes[best] < 1.8 * rest or other and PW._digits(other) != PW._digits(best):
            left.append((best, votes, x0, y0, x1, y1))
    return words, left


def _looks(crop, h, block=False):
    """One place of the page read on its own, three ways (block: and as a block of text)."""
    import pytesseract
    from PIL import Image, ImageFilter, ImageOps
    if crop.width < 10 or crop.height < 6:
        return []
    f = 46.0 / max(1.0, h)
    big = ImageOps.expand(ImageOps.autocontrast(crop.resize((max(1, int(crop.width * f)), max(1, int(crop.height * f))), Image.LANCZOS), cutoff=1), 24, 255)
    small = ImageOps.expand(ImageOps.autocontrast(crop.resize((max(1, int(crop.width * f * .68)), max(1, int(crop.height * f * .68))), Image.LANCZOS), cutoff=1), 18, 255)
    import side_by_side
    ways = ((big, 7), (small, 7), (big.filter(ImageFilter.GaussianBlur(1.6)), 7)) + (((small, 6),) if block else ())
    got = side_by_side.run([lambda im=im, psm=psm: re.sub(r'\s+', ' ', pytesseract.image_to_string(im, config='--psm %d --oem 1' % psm, lang='eng', timeout=8)).strip() for im, psm in ways])
    return [t for ok, t in got if ok]


# ── the readings of one page put together ───────────────────────────────────────────────────────────────────
ORDER = ('plain', 'soft', 'larger', 'no specks', 'columns', 'smaller')
_key = lambda s: re.sub(r'[^A-Z0-9]', '', str(s or '').upper())


def _good(r):
    """A reading that needs no second one: proved, and its number and date clearly read at their labels."""
    c = r.get('noCell')
    lost = [f.get('qty') is None and f.get('rate') is None for f in r['rows']]
    if (r.get('readings') or 1) < 3 and any(lost) and sum(lost) <= .5 * len(lost):
        return False                                                    # a line without the quantity the others have: another look
    return bool(r['proved'] and not r['doubts'] and r['no'] and r.get('noSure') and r['date'] and r.get('dateSure') and r['supplier']
                and c is not None and (c.c is None or c.c >= 75))


def _vote(values):
    """[(text, weight)] → (the value most readings agree on, letter by letter where they are as long as each other; share)."""
    tally = {}
    for v, w in values:
        if v:
            tally.setdefault(_key(v), [0.0, v])
            tally[_key(v)][0] += w
    if not tally:
        return '', 0.0
    total = sum(w for w, _ in tally.values())
    best = max(tally, key=lambda k: tally[k][0])
    return tally[best][1], tally[best][0] / total


def merge(got):
    """One reading out of several: the charges of the best proved one, the number and the date by vote."""
    import invoice_layout as L
    got = [g for g in got if g]
    if not got:
        return None

    def conf(r):
        c = [f.get('net_c') for f in r['rows'] if f.get('net_c') is not None]
        return sum(c) / len(c) if c else 0
    rank = lambda r: (r['proved'], bool(r['rowproof']), not r['doubts'], sum(f.get('net') is not None for f in r['rows']), conf(r))
    best = max(got, key=rank)
    if not best['proved']:
        fixed = _together(got)
        if fixed:
            best = dict(best, **fixed)
    out = dict(best)
    # the words of the charges as most readings have them: the one most like the others, of real words
    if len(got) > 1:
        import difflib
        import page_words as PW
        for f in out['rows']:
            same = [(x.get('desc') or '', r.get('way')) for r in got for x in r['rows'] if x.get('desc') and x.get('y') is not None and f.get('y') is not None and abs(x['y'] - f['y']) <= 6
                    and (x.get('net') is None or f.get('net') is None or abs(x['net'] - f['net']) < .011)]
            if len(same) >= 2:
                def worth(d, way):
                    ws = re.findall(r'[A-Za-z]{3,}', d)
                    real = sum(len(w) for w in ws if PW._known(w)) / max(1, len(re.sub(r'\s', '', d)))
                    like = sum(difflib.SequenceMatcher(None, d.lower(), o.lower()).ratio() for o, _ in same) / len(same)
                    return like + .5 * real + (.12 if way == 'agreed' else 0)
                f['desc'] = max(same, key=lambda s: worth(*s))[0]
            # a quantity or a price this reading lost and the others have: the one that fits the amount, else the one they agree on
            if f.get('y') is None or f.get('net') is None or f.get('qty') is not None and f.get('rate') is not None:
                continue
            more = [x for r in got for x in r['rows'] if x is not f and x.get('y') is not None and abs(x['y'] - f['y']) <= 6 and x.get('net') is not None and abs(x['net'] - f['net']) < .011]
            fits = next((x for x in more if x.get('qty') is not None and x.get('rate') is not None and f.get('qty') in (None, x['qty']) and f.get('rate') in (None, x['rate'])
                         and L._near(x['qty'], x['rate'], f['net'], x.get('qty_d', 0), x.get('rate_d', 2))), None)
            if fits:
                f.update({k: fits.get(k) for k in ('qty', 'qty_d', 'rate', 'rate_d', 'uom') if fits.get(k) is not None})
            elif f.get('qty') is None and f.get('rate') is None:
                qs = [x['qty'] for x in more if x.get('qty') is not None and x['qty'] > 0 and x.get('rate') is None]
                if qs and len(set(qs)) == 1:
                    f['qty'], f['qty_d'] = qs[0], next(x.get('qty_d', 0) for x in more if x.get('qty') == qs[0])
    for k in ('no', 'date'):
        top = max((r.get(k + 'Score') or 0) for r in got if r[k]) if any(r[k] for r in got) else 0
        cand = [(r[k], 1.0 + (.4 if r.get(k + 'Sure') else 0), r) for r in got if r[k] and (r.get(k + 'Score') or 0) >= top - 12]
        v, share = _vote([(a, b) for a, b, _ in cand])
        if v:
            src = max((r for a, _, r in cand if _key(a) == _key(v)), key=lambda r: r.get(k + 'Score') or 0)
            for x in ('', 'How', 'Sure', 'Score', 'Cell'):
                out[k + x] = src.get(k + x)
            others = [a for a, _, _ in cand if _key(a) != _key(v)]
            out[k + 'Others'] = list(dict.fromkeys(others + list(src.get(k + 'Others') or [])))[:3]
            out[k + 'Share'] = share
            out['_%sRead' % k] = src
            if others and share < .67:
                out[k + 'Sure'] = False
    names = [(r['supplier'], 1.0 + (.5 if r.get('supplierSure') else 0) + (.4 if L._LEGAL.search(r['supplier']) else 0)) for r in got if r['supplier']]
    v, share = _vote(names)
    if v:
        out['supplier'] = v
        out['supplierSure'] = any(r.get('supplierSure') for r in got if _key(r['supplier']) == _key(v)) and share >= .5
    if not out.get('terms'):
        out['terms'] = next((r['terms'] for r in got if r.get('terms')), '')
    if not out.get('more'):
        out['more'] = next((r['more'] for r in got if r.get('more')), [])
    out['readings'] = len(got)
    return out


def _together(got):
    """The lines of several readings laid over each other (they stand at the same height of the page): where they read an amount
    differently, the choice that makes the lines add up to a printed total or to the amount in words."""
    import itertools
    import invoice_layout as L
    base = max(got, key=lambda r: sum(f.get('net') is not None for f in r['rows']))
    lines = [dict(y=f.get('y'), f=f, alts=[], n=1) for f in base['rows'] if f.get('y') is not None]
    for r in got:
        for f in r['rows']:
            if f.get('y') is None:
                continue
            hit = min((x for x in lines if abs(x['y'] - f['y']) <= 5), key=lambda x: abs(x['y'] - f['y']), default=None)
            if hit is None:
                hit = dict(y=f['y'], f=f, alts=[], n=0)
                lines.append(hit)
            if r is not base:
                hit['n'] += 1
            q, p = f.get('qty') if f.get('qty') is not None else 1, f.get('rate')
            for v, w in ((f.get('net'), 1.0), (round(q * p, 2) if p is not None else None, .8), (round(f['gross'] - (f.get('tax') or 0), 2) if f.get('gross') is not None else None, .7)):
                if v is not None and v > 0:
                    hit['alts'].append((round(v, 2), w))
    lines.sort(key=lambda x: x['y'])
    goals = {}
    for r in got:
        t = r.get('tot') or {}
        if r.get('net') is not None:
            goals[round(r['net'], 2)] = goals.get(round(r['net'], 2), 0) + 1
        for k, vs, _, _ in t.get('lines') or []:
            if k in ('net', 'nett', 'total', 'gross') and vs:
                goals[round(vs[-1], 2)] = goals.get(round(vs[-1], 2), 0) + 1
        for g in (r.get('gross'), r.get('words')):
            if g is not None:
                for tx in {r2.get('tax') or 0 for r2 in got} | {0}:
                    goals[round(g - tx, 2)] = goals.get(round(g - tx, 2), 0) + 1
    opts = []
    for x in lines:
        tally = {}
        for v, w in x['alts']:
            tally[v] = tally.get(v, 0) + w
        o = sorted(tally, key=lambda v: -tally[v])[:4]
        if x['n'] <= max(1, len(got) // 2 - 1) and len(got) >= 3:
            o = o + [None]                                              # a line only one reading saw may be no line
        opts.append(o or [None])
    size = 1
    for o in opts:
        size *= len(o)
    while size > 60000:
        k = max(range(len(opts)), key=lambda i: len(opts[i]))
        size = size // len(opts[k]) * (len(opts[k]) - 1)
        opts[k] = opts[k][:-1]
    hits = []
    for pick in itertools.product(*opts):
        s = round(sum(v for v in pick if v is not None), 2)
        if s > 0 and s in goals:
            changes = sum(o.index(v) for o, v in zip(opts, pick))
            hits.append((changes, -goals[s], s, pick))
    if not hits:
        return None
    # many ways to choose make a wrong one fit by chance: the total before tax must agree with the tax and the total printed
    hits.sort(key=lambda h: h[:3])
    if len(hits) > 1 and hits[0][0] == hits[1][0] and hits[0][3] != hits[1][3] and hits[0][1] == hits[1][1]:
        return None                                                     # two ways as likely as each other: not decided
    _, _, s, pick = hits[0]
    rows = []
    for x, v in zip(lines, pick):
        if v is None:
            continue
        # the reading of that line that has this amount gives its words and figures
        src = next((f for r in got for f in r['rows'] if f.get('y') is not None and abs(f['y'] - x['y']) <= 5 and f.get('net') is not None and abs(f['net'] - v) < .006), x['f'])
        rows.append(dict(src, net=v))
    ref = max(got, key=lambda r: (abs((r.get('net') or -1) - s) < .011, r.get('gross') is not None, bool((r.get('tot') or {}).get('ok'))))
    tot = dict(ref.get('tot') or {})
    if tot.get('net') is None or abs(tot['net'] - s) > .011:
        for r in got:
            t = r.get('tot') or {}
            if t.get('net') is not None and abs(t['net'] - s) < .011:
                tot = dict(t)
                break
        else:
            tot['net'] = s
    tot['ok'] = True
    words = [r.get('words') for r in got if r.get('words')]
    if words and not tot.get('words'):
        tot['words'] = words[0]
    tot['taxed'] = any((r.get('tot') or {}).get('taxed') for r in got)
    res = L.solve(rows, tot, tot['taxed'])
    if not res['proved']:
        return None
    # sure only when the figures chosen stand on their own (quantity × price, amount + tax) or the choice was small
    alone = lambda f: L._near(f.get('qty') if f.get('qty') is not None else 1, f.get('rate'), f['net'], f.get('qty_d', 0), f.get('rate_d', 2)) or \
        f.get('tax') is not None and f.get('gross_c') is not None and abs(f['net'] + f['tax'] - (f.get('gross') or 0)) < .011
    open_ = [o for o in opts if len(o) > 1]
    if not L.tax_fits([f['net'] for f in rows], res.get('tax')) or size * len(goals) > 40 and open_ and not all(alone(f) for f in rows):
        res['proved'], res['doubts'], res['chosen'] = False, ['amounts'], True       # chosen to fit: that they fit proves nothing
    res['notes'] = list(res['notes']) + ['Two or more readings of the page were put together; the lines then add up to the printed total']
    return dict(res, tot=tot)


# ── a second look at the number and the date alone ──────────────────────────────────────────────────────────
_FOLD = str.maketrans('ILOQDSZBGT', '1100052867')


def _box(cell, value):
    """The place of a value inside its cell: (x0, x1) — from the words that make it up; letters and figures that look the same
    count as the same, a label printed close before it is left out."""
    k = _key(value).translate(_FOLD)
    ws = [w for w in cell.words or [] if _key(w[2])]
    best = None
    for a in range(len(ws)):
        t = ''
        for b in range(a, min(len(ws), a + 5)):
            t += _key(ws[b][2]).translate(_FOLD)
            if k and k in t:
                x0, x1 = ws[a][0], ws[b][1]
                if t != k:
                    one = (x1 - x0) / max(1, len(t))                     # "No:CI2026…" in one word: its part of the width
                    i = t.index(k)
                    x0, x1 = x0 + one * i * .92, x1 - one * (len(t) - i - len(k)) * .92
                if best is None or x1 - x0 < best[1] - best[0]:
                    best = (x0, x1)
                break
    return best or (cell.x0, cell.x1)


def look_again(img, cell, value, slope=0.0, page_width=None):
    """The value read again on its own, three ways: [text, …]."""
    import pytesseract
    from PIL import Image, ImageFilter, ImageOps
    if cell is None or not cell.h:
        return []
    W = page_width or (595.0 if img.width <= img.height else 842.0)
    k = img.width / W
    x0, x1 = _box(cell, value)
    y = cell.y + slope * (x0 + x1) / 2
    h = max(cell.h, 4.5)
    crop = img.crop((max(0, int((x0 - 1.1 * h) * k)), max(0, int((y - 1.05 * h) * k)), min(img.width, int((x1 + 1.1 * h) * k)), min(img.height, int((y + 1.05 * h) * k))))
    if crop.width < 12 or crop.height < 6:
        return []
    g = crop.convert('L')
    f = 46.0 / max(1.0, h * k)                                          # capitals 46 pixels high
    big = g.resize((max(1, int(g.width * f)), max(1, int(g.height * f))), Image.LANCZOS)
    big = ImageOps.expand(ImageOps.autocontrast(big, cutoff=1), 24, 255)
    small = g.resize((max(1, int(g.width * f * .68)), max(1, int(g.height * f * .68))), Image.LANCZOS)
    small = ImageOps.expand(ImageOps.autocontrast(small, cutoff=1), 18, 255)
    ways = [(big, '--psm 7'), (small, '--psm 7'), (big.filter(ImageFilter.GaussianBlur(1.4)), '--psm 7'), (big.point(lambda v: 255 if v > 150 else 0), '--psm 8')]
    out = []
    for im, cfg in ways:
        try:
            out.append(re.sub(r'\s+', ' ', pytesseract.image_to_string(im, config=cfg + ' --oem 1', lang='eng', timeout=8)).strip())
        except Exception:  # noqa: BLE001
            continue
        if len(out) == 2 and _key(out[0]) == _key(out[1]) == _key(value):
            break
    return out


def confirm(best, got, img):
    """The number and the date read again on their own; what most readings say is kept, and it is sure only when they agree."""
    import invoice_layout as L
    for k in ('date', 'no'):
        v = best.get(k)
        if not v:
            continue
        src = best.get('_%sRead' % k) or best
        cell = src.get(k + 'Cell')
        slope = getattr(src.get('_rows'), 'slope', 0.0)
        seen = [(r[k], 1.0) for r in got if r[k] and (r.get(k + 'Score') or 0) >= (best.get(k + 'Score') or 0) - 12]
        again = []
        for t in look_again(img, cell, src.get('_%sRaw' % k) or v, slope):
            x = (v if v in L.day_first(t) else L.scan_date(t)) if k == 'date' else _number_in(t, v)
            if x:
                again.append(x)
        votes = seen + [(x, 1.0) for x in again]
        w, share = _vote(votes)
        if k == 'no' and w and share < .75:
            w2 = _letters([x for x, _ in votes])
            w = w2 or w
        if w and _key(w) != _key(v):
            best.setdefault('notes', []).append('%s read as %s and as %s' % ('Invoice number' if k == 'no' else 'Invoice date', v, w))
        others = list(dict.fromkeys(x for x, _ in votes if _key(x) != _key(w)))
        n = sum(1 for x, _ in votes if _key(x) == _key(w))
        best[k] = w or v
        best[k + 'Others'] = others[:3]
        best[k + 'Sure'] = bool(best.get(k + 'Sure')) and n >= 2 and n >= 3 * (len(votes) - n)
        if k == 'no':
            best['no'] = L.upper_look(best['no'])
            t, told = best['no'], False
            for r in [src] + [g for g in got if g is not src and _key(g.get('no')).translate(_FOLD) == _key(best['no']).translate(_FOLD)][:1]:
                try:
                    t, told = twins(img, r.get('_rows') or [], r.get('noCell'), best['no'], getattr(r.get('_rows'), 'slope', 0.0))
                except Exception:  # noqa: BLE001
                    t, told = best['no'], False
                if told:
                    break
            doubt = False
            if not told:
                t, doubt = L.look_alikes(best['no'], best.get('date'))
                doubt = doubt or img.info.get('steep', 1) < .37 and bool(_flip(t))         # out of focus: I or 1 cannot be told, so it is said
            else:
                # the print says T1202612…, the year in the number says TI202612…: the usual form, shown to be checked
                t2, _ = L.look_alikes(t, best.get('date'))
                if _key(t2) != _key(t):
                    best['noOthers'], best['no'] = [t] + [x for x in best['noOthers'] if _key(x) != _key(t2)][:1], t2
                    t, told, doubt = t2, False, True
            if _key(t) != _key(best['no']):
                best['noOthers'], best['no'] = [x for x in [best['no']] + best['noOthers'] if _key(x) != _key(t)][:2], t
            if told:                                                    # the print itself tells I from 1 and O from 0: readings that differ only in those agree
                same = sum(1 for x, _ in votes if _key(x).translate(_FOLD) == _key(t).translate(_FOLD))
                best['noOthers'] = [x for x in best['noOthers'] if _key(x).translate(_FOLD) != _key(t).translate(_FOLD)]
                best['noSure'] = (src.get('noScore') or 0) >= 60 and same >= 2 and same >= 3 * (len(votes) - same)
            else:
                best['noSure'] = best['noSure'] and not doubt
                if not best['noSure'] and not best['noOthers'] and _flip(best['no']):
                    best['noOthers'] = [_flip(best['no'])]                     # what else it may be is said with it
        if k == 'date' and not L.likely_date(best[k]):
            best['dateSure'] = False
    return best


def _number_in(t, like):
    """The number in a cut-out that may hold its label too ("INV NO : DT-38379")."""
    import invoice_layout as L
    lab = L.find_labels(t)
    lab = [x for x in lab if x[2] == 'no']
    if lab:
        t = t[lab[-1][1]:]
    v = L.as_number(t.strip(' :.'), True) or L.as_number(re.sub(r'\s+', '', t), True)      # "EFL/IN V/2026/2263"
    if not v:
        return ''
    if _key(like).startswith('INV'):                                    # the box's line before it: "nwv-2026…", "1NV-2026…"
        v = re.sub(r'^(?:[Il1|]?[NnHhMm][VvWw]|[NnWwMm][WwVv]{1,2})(?=[-/.]?\d{2})', 'INV', v)
    a, b = _key(v), _key(like)
    return v if abs(len(a) - len(b)) <= 2 else ''


def _letters(values):
    """Letter by letter, what most of the readings of the usual length say."""
    from collections import Counter
    n = Counter(len(v) for v in values).most_common(1)[0][0]
    vs = [v for v in values if len(v) == n]
    if len(vs) < 3:
        return ''
    out = ''
    for i in range(n):
        c, m = Counter(v[i] for v in vs).most_common(1)[0]
        if m * 2 <= len(vs):
            return ''
        out += c
    return out


def _head(img, best, keep, today=None):
    """The company's name, the number or the date not found: the top of the page once more on its own (a large letterhead is
    passed over when the whole page is read as one block of text)."""
    import invoice_layout as L
    if best['supplier'] and best.get('supplierSure') and best['no'] and best['date']:
        return
    import page_cells
    g = keep.get('plain')
    if g is None:
        g = keep['plain'] = _wiped(_clean(_focus(_grey(img))), keep)
    k = g.width / (595.0 if g.width <= g.height else 842.0)
    for part, cfg in ((.26, '--psm 4'), (.5, '--psm 11')):
        if best['supplier'] and best.get('supplierSure') and (best['no'] and best['date'] or part < .3):
            continue
        try:
            rows = page_cells.from_ocr(_data(g.crop((0, 0, g.width, int(g.height * part))), cfg, 30), k)
        except Exception:  # noqa: BLE001
            continue
        name, how, sure = L.issuer(rows)
        if name and (not best['supplier'] or sure and not best.get('supplierSure')):
            best['supplier'], best['supplierHow'], best['supplierSure'] = name, how, sure
        if part > .3 and not (best['no'] and best['date']):
            head = L.find_head(rows)[0]
            hd = L.header(rows, head, today)
            for x in ('no', 'date'):
                if not best[x] and hd[x]:
                    for y in ('', 'How', 'Sure', 'Others', 'Score', 'Cell'):
                        best[x + y] = hd.get(x + y)
                    best['_%sRead' % x] = dict(hd, _rows=rows)


def _agreed(raw, today=None):
    """The layout reading of the words most readings agree on (page_words.py), or None."""
    try:
        import invoice_layout as L
        import page_cells
        import page_words as PW
        m = PW.slope_of([ln for _, ln in raw])
        ws, _ = PW.agree([PW.level(w, m) for w, _ in raw])
        rows = page_cells.from_words(ws, m)
        r = L.read(rows, today)
        r['_rows'], r['way'] = rows, 'agreed'
        return r
    except Exception:  # noqa: BLE001
        return None


def _zero_like(pic, raw):
    """(the words most readings agree on, the 6s and 8s among them that cannot be told from the page's 0s, the slope)."""
    import page_digits
    import page_words as PW
    m = PW.slope_of([ln for _, ln in raw])
    ws, _ = PW.agree([PW.level(w, m) for w, _ in raw])
    d = page_digits.Digits(pic, ws, pic.width / (595.0 if pic.width <= pic.height else 842.0), m)
    d.check()
    same = {(round(ws[i][0], 2), round(ws[i][1], 2)): v for i, v in d.same.items()}
    return ws, same if same and _same_print(list(ws), [], same) else {}, m


def _dotted(pic, raw, today=None):
    """The reading most readings agree on with the 6s and 8s that are the page's zeros taken for zeros (_same_print) — or None when the
    page has none. Every figure is changed by the same rule: what then adds up to the printed total is proved by it."""
    try:
        import invoice_layout as L
        import page_cells
        ws, same, m = _zero_like(pic, raw)
        for every in (True, False) if same else ():
            mine = list(ws)
            _same_print(mine, [], same, every)
            rows = page_cells.from_words(mine, m)
            r = L.read(rows, today)
            r['_rows'], r['way'] = rows, 'dotted zeros'
            if r['proved']:
                return r
    except Exception:  # noqa: BLE001
        pass
    return None


def read(img, today=None, most=5, first=None):
    """The page read as an invoice of any layout (invoice_layout.read's answer, and the rows it came from) or None."""
    import invoice_layout as L
    keep, got, raw = {}, [], []
    order = list(ORDER)
    if coloured(img):
        order.insert(1, 'with ink')
    t0 = page_clock.spent()
    for n, name in enumerate(order[:most]):
        if n >= 2 and got and page_clock.over(1.0 + (page_clock.spent() - t0) / n):       # one more reading and the last look would take too long
            break
        try:
            rows = words(img, name, keep, raw)
        except Exception:  # noqa: BLE001 — a reading that took too long: the next one
            continue
        if not rows:
            continue
        r = L.read(rows, today)
        r['_rows'], r['way'] = rows, name
        got.append(r)
        if _good(r):
            break
        if len(got) >= 2:
            m = merge(got)
            if m and _good(m) and (m.get('noShare') or 0) >= .99:
                break
        if len(raw) >= 3 and not any(g['proved'] for g in got):
            r = _agreed(raw, today)                                      # word by word: each reading lost something else
            if r and r['proved']:
                got.append(r)
                m = merge(got)
                if m and _good(m):
                    break
    if not got:
        return None
    if len(raw) >= 2 and not any(g['proved'] for g in got) and keep.get('plain') is not None:
        r = _dotted(keep['plain'], raw, today)
        if r:
            r['notes'] = list(r['notes']) + ['The 0 of this typeface reads like a 6 or an 8 here; with every one of them taken for a 0 the lines come to the printed total']
            got.append(r)
    if len(raw) >= 3 and not any(g['way'] == 'agreed' for g in got):
        r = _agreed(raw, today)
        if r:
            got.append(r)
    best = merge(got)
    _head(img, best, keep, today)
    try:
        g = _focus(_grey(img))
        best['blur'] = g.info.get('steep', 1) < OUT_OF_FOCUS
        if keep.get('zeros'):
            soft, g = g.info.get('steep', 1), _wiped(g, keep)
            g.info['steep'] = soft
        confirm(best, got, g)
    except Exception:  # noqa: BLE001
        pass
    if best.get('blur') and best['proved'] and not keep.get('zeros') and best.get('way') != 'dotted zeros' and keep.get('plain') is not None:
        try:                                                              # the same 0 read as a 6 in a line and in the total adds up too
            best['zerosAlike'] = bool(_zero_like(keep['plain'], raw)[1])
        except Exception:  # noqa: BLE001
            pass
    best['zeros'] = bool(keep.get('zeros'))
    best['_rows'] = best.get('_rows') or got[0]['_rows']
    return best


# ── I or 1, O or 0, S or 5: told by the print itself ────────────────────────────────────────────────────────
_GH, _GW = 30, 30


def _glyphs(img, x0, x1, y, h, k, n=0):
    """The characters of a printed word cut apart at the white between them: [30 x 30 picture (list of 0..1), width ÷ height, top, height].
    n: how many there are, when known — characters that touch are cut apart where the least ink joins them."""
    from PIL import Image, ImageOps
    crop = img.crop((max(0, int((x0 - .25 * h) * k)), max(0, int((y - .85 * h) * k)), min(img.width, int((x1 + .25 * h) * k)), min(img.height, int((y + .85 * h) * k))))
    if crop.width < 6 or crop.height < 6:
        return []
    f = 44.0 / max(1.0, h * k)
    g = ImageOps.autocontrast(crop.convert('L').resize((max(1, int(crop.width * f)), max(1, int(crop.height * f))), Image.LANCZOS), cutoff=1)
    W, H = g.size
    px = g.load()
    dark = [[px[x, yy] < 140 for x in range(W)] for yy in range(H)]
    # the line of the word: rows with ink, the neighbours above and below left out
    rows = [sum(r) for r in dark]
    mid = H // 2
    a = b = mid
    if not any(rows[max(0, mid - 8):mid + 8]):
        return []
    while a > 0 and rows[a - 1] > 0 or a > mid - 12 and a > 0:
        a -= 1
    while b < H - 1 and rows[b + 1] > 0 or b < mid + 12 and b < H - 1:
        b += 1
    cols = [any(dark[yy][x] for yy in range(a, b + 1)) for x in range(W)]
    spans, x = [], 0
    while x < W:
        if not cols[x]:
            x += 1
            continue
        x_0 = x
        while x < W and cols[x]:
            x += 1
        ys = [yy for yy in range(a, b + 1) if any(dark[yy][q] for q in range(x_0, x))]
        if (x - x_0) * (ys[-1] + 1 - ys[0]) >= 12:                          # not a speck
            spans.append((x_0, x, ys[0], ys[-1] + 1))
    tall = max((u - t for _, _, t, u in spans), default=0)
    while spans and len(spans) < n <= len(spans) + 5:
        i = max(range(len(spans)), key=lambda j: spans[j][1] - spans[j][0])
        x_0, x, t, u = spans[i]
        if x - x_0 < .85 * tall:
            break
        side = int(.24 * tall)
        ink = [sum(dark[yy][q] for yy in range(a, b + 1)) for q in range(x_0, x)]
        c = min(range(side, max(side + 1, len(ink) - side)), key=lambda q: (ink[q] + .5 * (ink[q - 1] + ink[min(q + 1, len(ink) - 1)]), abs(q - len(ink) / 2))) + x_0
        two = []
        for p, q in ((x_0, c), (c, x)):
            ys = [yy for yy in range(a, b + 1) if any(dark[yy][z] for z in range(p, q))]
            if ys:
                two.append((p, q, ys[0], ys[-1] + 1))
        if len(two) < 2:
            break
        spans[i:i + 1] = two
    out = []
    for x_0, x, t, u in spans:
        part = ImageOps.invert(g.crop((x_0, t, x, u)))
        s = _GH / max(1, u - t)
        w = max(1, min(_GW, int(round((x - x_0) * s))))
        pic = Image.new('L', (_GW, _GH), 0)
        pic.paste(part.resize((w, _GH), Image.BOX if s < 1 else Image.BILINEAR), ((_GW - w) // 2, 0))
        out.append(([v / 255.0 for v in ((getattr(pic, 'get_flattened_data', None) or pic.getdata)())], (x - x_0) / max(1, u - t), t, u - t))
    return out


def _alike(a, b):
    """0..1: how much two characters are the same print."""
    (p, wa, _, _), (q, wb, _, _) = a, b
    both = sum(min(x, y) for x, y in zip(p, q))
    any_ = sum(max(x, y) for x, y in zip(p, q))
    return both / max(1e-6, any_) - .8 * abs(wa - wb)


_LETTERS = {'1': ('1', 'I'), 'I': ('I', '1'), 'L': ('L', 'I', '1'), '0': ('0', 'O'), 'O': ('O', '0'), '5': ('5', 'S'), 'S': ('S', '5'), '2': ('2', 'Z'), 'Z': ('Z', '2'),
            '8': ('8', 'B'), 'B': ('B', '8'), '7': ('7', 'T'), 'T': ('T', '7'), '6': ('6', 'G'), 'G': ('G', '6'), 'l': ('1', 'I'), '|': ('1', 'I')}


_BLUR_GAP = .1


def twins(img, rows, cell, value, slope=0.0):
    """(the number with every I / 1, O / 0, S / 5, Z / 2, B / 8, T / 7, G / 6 as printed, all of them decided) — each compared with the
    same letters and figures elsewhere on the page, first of all with the figures of the number itself (the same print), and by its
    place: between figures stands a figure, between letters a letter. Unchanged where the page has nothing to compare with."""
    value = str(value or '')
    where = [i for i, ch in enumerate(value) if ch in _LETTERS]
    if not where or cell is None or not cell.h:
        return value, not where
    k = img.width / (595.0 if img.width <= img.height else 842.0)
    x0, x1 = _box(cell, value)
    chars = [ch for ch in value if not ch.isspace()]
    mine = _glyphs(img, x0, x1, cell.y + slope * (x0 + x1) / 2, cell.h, k, len(chars))
    if len(mine) == len(chars) + 1 and mine[0][1] < .5 and chars[0] not in '1IL':
        mine = mine[1:]                                                 # the colon before it
    seen = len(mine) == len(chars)
    fig, let = lambda ch: ch.isdigit(), lambda ch: ch.isalpha()
    at = lambda i: chars[i] if 0 <= i < len(chars) else ''
    refs, own, usual = {}, {}, .75
    blur = _BLUR_GAP if img.info.get('steep', 1) < .37 else 0
    top = lambda gl, others: (lambda v: sum(v) / len(v) if v else None)(sorted((_alike(gl, g) for g in others), reverse=True)[:2])
    if seen:
        want = {c for ch in chars for c in _LETTERS.get(ch, ())} | {ch for ch in chars if fig(ch)}
        for i, ch in enumerate(chars):                                  # the figures between figures: the same print for certain
            if fig(ch) and fig(at(i - 1)) and (fig(at(i + 1)) or not at(i + 1)):
                own.setdefault(ch, []).append((i, mine[i]))
        n = 0
        # the print most like the number's own first: letters of its size, not the letterhead's
        near = sorted((c for r in rows for c in r.cells if c is not cell and c.h and .6 * cell.h <= c.h <= 1.7 * cell.h), key=lambda c: abs(c.h - cell.h) + .02 * abs(c.y - cell.y) / max(1.0, cell.h))
        for c in near:
            for wx0, wx1, t, conf in c.words:
                if conf is None or conf < 88 or n > 60:
                    continue
                if not (re.fullmatch(r'[\d,./\-]{4,}', t) and re.search(r'\d{2}', t) or re.fullmatch(r'[A-Z]{4,}', t)) or not any(ch in want and len(refs.get(ch, ())) < 8 for ch in t):
                    continue
                n += 1
                got = _glyphs(img, wx0, wx1, c.y + slope * (wx0 + wx1) / 2, c.h, k)
                if len(got) == len(t):
                    for ch, gl in zip(t, got):
                        if ch in want and len(refs.get(ch, ())) < 8:
                            refs.setdefault(ch, []).append(gl)
        # how alike the same figure is here and elsewhere on the page: less for a number printed bold
        known = sorted(v for v in (top(g, refs.get(ch, [])) for ch, gs in own.items() for _, g in gs) if v is not None)
        usual = known[len(known) // 2] if known else usual
    out, sure = [], seen
    for i, ch in enumerate(chars):
        a, b = out[-1] if out else '', at(i + 1)
        if ch not in _LETTERS:
            out.append(ch)
            continue
        d = next(c for c in _LETTERS[ch] if fig(c))
        if fig(a) and (fig(b) or ch in '1IL0O' and fig(at(i - 2)) or fig(ch) and not b):
            out.append(d)                                               # among figures: a figure
            continue
        if let(a) and let(b) and b != 'l':                              # among letters: a letter
            out.append('I' if ch in 'l|' else ch if let(ch) else _LETTERS[ch][1])
            continue
        said = 'I' if ch in 'l|' else _LETTERS[ch][-1 if fig(ch) else 0]       # its letter
        early = not a and let(b) or let(a) and b and b in '-/.'          # "1N2026…", "S1-1093": in the letters before the number
        if not seen:
            sure = False
            out.append(said if early else d if ch in 'l|' else ch)
            continue
        best = []
        for c in _LETTERS[ch]:
            near = [g for j, g in own.get(c, ()) if j != i]
            ws = sorted(g[1] for g in near or refs.get(c, []))
            best.append([c, top(mine[i], near + refs.get(c, [])), ws[len(ws) // 2] if ws else None])
        have = [x for x in best if x[1] is not None]
        if not have:
            sure = False
            out.append(said if early else d if ch in 'l|' else ch)
            continue
        other = [x[2] for x in best if x[2] is not None]
        for x in best:
            s_ = x[1] if x[1] is not None else min(.70, usual - .05)       # nothing of that letter on the page: a fair likeness
            if x[2] is not None and (len(other) < 2 or max(other) - min(other) >= .06):
                s_ -= min(.3, max(0.0, abs(mine[i][1] - x[2]) - .03)) * 1.2
            if let(x[0]) and early:
                s_ += .1
            elif fig(x[0]) and a and a in '-/.' and fig(b):
                s_ += .1                                               # "OD-22371": the number after the letters
            x.append(s_)
        best.sort(key=lambda x: -x[3])
        gap = best[0][3] - best[1][3]
        if blur or gap < (.05 if (best[0][1] or 0) >= min(.72, usual - .06) else .1) or best[0][3] < .45:
            sure = False
        if blur and gap < blur:                                         # out of focus: the reading stands unless the print is clearly another one
            out.append(('I' if early else '1') if ch in 'l|' else ch)
            continue
        out.append(best[0][0] if gap >= .02 or ch in 'l|' else said if early else ch)
    it = iter(out)
    return ''.join(ch if ch.isspace() else next(it) for ch in value), sure


def _flip(no):
    """The other way to read a number whose letters and figures look the same ("S12611908" → "SI2611908"), or ''."""
    s = str(no or '')
    if re.match(r'[17]1(?=20[23]\d(?:0[1-9]|1[0-2]))', s):
        return 'TI' + s[2:]                                              # a year and month after two figures: "TI202612-…"
    m = re.match(r'[A-Z]{1,4}(?=[10]\d)', s) or re.match(r'[A-Z]{0,4}(?=[IOSZBGT]\d{2})', s) or re.match(r'(?=[1705]\d{3})', s)
    if not m:
        return ''
    i = m.end()
    return s[:i] + next(c for c in _LETTERS[s[i]] if c != s[i]) + s[i + 1:]


# ── Claude's number looked for by Tesseract ─────────────────────────────────────────────────────────────────
def _distance(a, b, most):
    """Letters to change to make b of a (edit distance), most + 1 when more than `most`."""
    if abs(len(a) - len(b)) > most:
        return most + 1
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[-1] + 1, prev[j - 1] + (x != y)))
        if min(cur) > most:
            return most + 1
        prev = cur
    return prev[-1]


def L_number(t):
    import invoice_layout as L
    return L.as_number(t, True)


class Head:
    """The head of a page read by Tesseract, once, to check what another reader took from it."""

    def __init__(self, img, part=.55):
        import page_cells
        import invoice_layout as L
        self.grey = _focus(_grey(img))
        self.blur = self.grey.info.get('steep', 1) < OUT_OF_FOCUS
        g = _clean(self.grey)
        self.k = g.width / (595.0 if g.width <= g.height else 842.0)
        keep, top = {}, g.crop((0, 0, g.width, int(g.height * part)))
        _, data = _plain_zeros(top, '--psm 6', _data(top, '--psm 6', 30), keep)
        if keep.get('zeros'):
            soft = self.grey.info.get('steep', 1)
            self.grey = _wiped(self.grey, {'zeros': [(x0, y0 * top.height / g.height, x1, y1 * top.height / g.height) for x0, y0, x1, y1 in keep['zeros']]})
            self.grey.info['steep'] = soft
        self.rows = page_cells.from_ocr(data, self.k)
        self.slope = getattr(self.rows, 'slope', 0.0)
        head = L.find_head(self.rows)[0]
        self.found = L.header(self.rows, head)

    def number(self, no):
        """('same' | 'other' | '', the number as Tesseract reads it): 'same' when the head of the page has the number character by
        character, 'other' when what stands at its place — or beside the invoice number's label — reads differently, more than once."""
        import invoice_layout as L
        want = _key(no)
        if len(want) < 3:
            return '', ''
        whole = r'(?<![A-Za-z0-9])' + r'[\s\-–/_.]*'.join('[A-Za-z0-9]' if ch == '?' else re.escape(ch) for ch in str(no).upper() if ch.isalnum() or ch == '?') + r'(?![A-Za-z0-9])'
        if '?' in str(no):
            # a figure the other reader could not make out: this reading has it, when everything else is the same
            h = self.found
            again = look_again(self.grey, h['noCell'], h['no'], self.slope) if h.get('noCell') is not None else []
            for t in [c.t for r in self.rows for c in r.cells] + again:
                m = re.search(whole, t.upper())
                if m:
                    return 'filled', L.as_number(t[m.start():m.end()], True) or t[m.start():m.end()]
            return '', ''
        if any(re.search(whole, c.t.upper()) for r in self.rows for c in r.cells):
            return 'same', no
        fold = want.translate(_FOLD)
        near = None
        for r in self.rows:
            for c in r.cells:
                ck = _key(c.t)
                if want in ck:
                    # the whole number: not a piece of a longer one ("1234" in "PO-51234")
                    for m in re.finditer(r'[A-Za-z0-9][A-Za-z0-9/_.\- ]*', c.t):
                        if _key(m.group(0)) == want or _key(m.group(0)).endswith(want) and len(_key(m.group(0))) - len(want) <= 14:
                            return 'same', no
                f = ck.translate(_FOLD)
                if fold in f:
                    near = (0, c)
                elif len(want) >= 5:
                    for n in (len(fold), len(fold) - 1, len(fold) + 1):
                        for i in range(0, max(0, len(f) - n) + 1):
                            d = _distance(fold, f[i:i + n], 2)
                            if d <= (1 if len(want) < 8 else 2) and (near is None or d < near[0]):
                                near = (d, c)
        if near is None:
            h = self.found
            v, c = h.get('no') or '', h.get('noCell')
            # another number altogether at the invoice number's own label
            if v and (h.get('noScore') or 0) >= 95 and c is not None and (c.c is None or c.c >= 60):
                seen = self._again(c, v)
                if any(_key(x) == want for x in seen):
                    return 'same', no
                if any(_key(x) == _key(v) for x in seen):
                    return 'other', v
            return '', ''
        cell = near[1]
        if near[0] == 0:                                                # only letters and figures that look the same differ
            v, told = twins(self.grey, self.rows, cell, no, self.slope)
            if told:
                return ('same', no) if _key(v) == want else ('other', v)
        seen = self._again(cell, no)
        if any(_key(v) == want for v in seen):
            return 'same', no
        if near[0] == 0:
            return '', ''                                               # I or 1 cannot be told here
        for v in seen:
            if sum(1 for x in seen if _key(x) == _key(v)) >= 2 and _distance(_key(v), want, 3) <= 3:
                return 'other', v
        # 1D08: the readings differ from each other elsewhere ("LG" read as "16"), but every one of them has the same other figure at
        # the one place that is in doubt
        got = []
        for t in [cell.t] + seen:
            f = _key(t).translate(_FOLD)
            w = min((f[i:i + len(fold)] for i in range(len(f) - len(fold) + 1)), key=lambda x: sum(a != b for a, b in zip(x, fold)), default='')
            if w and sum(a != b for a, b in zip(w, fold)) <= 3:
                got.append(w)
        if len(got) >= 3:
            off = [i for i, ch in enumerate(fold) if ch.isdigit() and all(w[i] != ch for w in got) and len({w[i] for w in got}) == 1 and got[0][i].isdigit()]
            if len(off) == 1:
                m = re.search(r'[A-Za-z0-9][A-Za-z0-9/_.\-]{%d,}$' % max(2, len(want) - 2), cell.t.strip())
                base = L_number(m.group(0)) if m else ''
                return 'other', base if base and _distance(_key(base), want, 3) <= 2 else want[:off[0]] + got[0][off[0]] + want[off[0] + 1:]
        return '', ''

    def _again(self, cell, no):
        """The numbers read when the cell is looked at on its own (a space read inside a number taken out)."""
        import invoice_layout as L
        out = []
        for t in look_again(self.grey, cell, no, self.slope):
            t = self._after_label(t)
            v = L.as_number(t, True)
            w = L.as_number(re.sub(r'\s+', '', t), True)
            v = w if w and (not v or _key(w) == _key(no) or len(_key(v)) < len(_key(w)) <= len(_key(no)) + 1) else v
            if v:
                out.append(v)
        return out

    def date(self, day):
        """The same for the invoice date (dd/mm/yyyy)."""
        import invoice_layout as L
        if not day:
            return '', ''
        if any(d[0] == day for r in self.rows for c in r.cells for d in L.find_dates(c.t)):
            return 'same', day
        h = self.found
        v, c = h.get('date') or '', h.get('dateCell')
        if not v or (h.get('dateScore') or 0) < 60 or c is None:
            return '', ''
        seen = [x for x in (L.scan_date(self._after_label(t, 'date')) for t in look_again(self.grey, c, v, self.slope)) if x]
        if day in seen:
            return 'same', day
        return ('other', v) if seen.count(v) >= 1 and L.likely_date(v) else ('', '')

    @staticmethod
    def _after_label(t, kind='no'):
        import invoice_layout as L
        lab = [x for x in L.find_labels(t) if x[2] == kind]
        return t[lab[-1][1]:] if lab else t


def find_number(img, no, part=.55):
    return Head(img, part).number(no)
