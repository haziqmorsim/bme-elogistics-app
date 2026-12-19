# BoilerMech 1C88 — recolour the older stylesheets in place: every teal / cyan / sky accent becomes cobalt.
# The rule: keep each colour's WCAG luminance exactly (so every contrast pair in the old design keeps its ratio),
# turn the hue to cobalt (OKLCH 263) and set the chroma from the cobalt ramp, scaled by how saturated the old colour was.
# Usage: python3 recolor2.py [--dry] files...   (CSS files whole; HTML files: <style> blocks and style="" only)
import re, sys, math
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from oklch import rgb_to_oklch, oklch_to_rgb

HUE_LO, HUE_HI, HUE_TO = 170.0, 250.0, 263.0
TEAL = [(0.0, .0), (.10, .02), (.20, .035), (.30, .05), (.39, .062), (.44, .072), (.511, .086), (.60, .104), (.704, .123),
        (.785, .133), (.855, .125), (.91, .09), (.953, .05), (.984, .014), (1.0, .0)]
RAMP = [(0.0, .0), (.10, .015), (.20, .03), (.30, .045), (.36, .07), (.40, .11), (.46, .165), (.53, .185), (.62, .17), (.72, .135),
        (.78, .10), (.84, .07), (.90, .045), (.95, .028), (.99, .006), (1.0, .0)]

def interp(tab, x):
    for (x0, y0), (x1, y1) in zip(tab, tab[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0 or 1)
    return tab[-1][1]

def lum(rgb):
    def ch(c):
        c /= 255.0
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    r, g, b = rgb
    return .2126 * ch(r) + .7152 * ch(g) + .0722 * ch(b)

CACHE = {}
def remap(r, g, b):
    key = (round(r), round(g), round(b))
    if key in CACHE: return CACHE[key]
    L0, C0, h0 = rgb_to_oklch(*key)
    if C0 < .008 or not (HUE_LO <= h0 < HUE_HI):
        CACHE[key] = None; return None
    sat = min(1.0, C0 / max(interp(TEAL, L0), 1e-3))
    Y0 = lum(key)
    lo, hi = 0.0, 1.0
    out = key
    for _ in range(40):
        L = (lo + hi) / 2
        C = min(interp(RAMP, L) * sat, C0 * 1.9 + .01)
        out = oklch_to_rgb(L, C, HUE_TO)
        if lum(out) < Y0: lo = L
        else: hi = L
    CACHE[key] = out
    return out

HEX = re.compile(r'(?<![\w&])#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b')
RGB = re.compile(r'(rgba?)\(\s*(\d+(?:\.\d+)?)(\s*,\s*|\s+)(\d+(?:\.\d+)?)(\s*,\s*|\s+)(\d+(?:\.\d+)?)')

def recolor_text(t, stats):
    def hx(m):
        h = m.group(1); orig = h
        if len(h) in (3, 4): h = ''.join(c * 2 for c in h)
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        n = remap(r, g, b)
        if n is None: return m.group(0)
        a = h[6:8] if len(h) == 8 else ''
        stats['n'] += 1
        s = '%02x%02x%02x' % n + a
        return '#' + (s.upper() if orig.isupper() and any(c.isalpha() for c in orig) else s)
    def rg(m):
        r, g, b = float(m.group(2)), float(m.group(4)), float(m.group(6))
        if max(r, g, b) > 255: return m.group(0)
        n = remap(r, g, b)
        if n is None: return m.group(0)
        stats['n'] += 1
        return '%s(%d%s%d%s%d' % (m.group(1), n[0], m.group(3), n[1], m.group(5), n[2])
    t = HEX.sub(hx, t)
    t = RGB.sub(rg, t)
    return t

def recolor_html(t, stats):
    t = re.sub(r'(<style\b[^>]*>)(.*?)(</style>)', lambda m: m.group(1) + recolor_text(m.group(2), stats) + m.group(3), t, flags=re.S | re.I)
    t = re.sub(r'(\sstyle=")([^"]*)(")', lambda m: m.group(1) + recolor_text(m.group(2), stats) + m.group(3), t)
    t = re.sub(r"(\sstyle=')([^']*)(')", lambda m: m.group(1) + recolor_text(m.group(2), stats) + m.group(3), t)
    return t

if __name__ == '__main__':
    args = sys.argv[1:]
    dry = '--dry' in args
    files = [a for a in args if a != '--dry']
    total = 0
    for f in files:
        t = open(f, encoding='utf-8').read()
        st = {'n': 0}
        nt = recolor_html(t, st) if f.endswith('.html') else recolor_text(t, st)
        if st['n']:
            total += st['n']
            print('%5d  %s' % (st['n'], f))
            if not dry and nt != t:
                open(f, 'w', encoding='utf-8').write(nt)
    print('total', total, '(dry run)' if dry else '')
