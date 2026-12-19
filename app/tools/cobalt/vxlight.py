# BoilerMech 1C88 — a real light theme for the AI check page (invoice_verification.html).
# Until now the page drew its dark design and turned it light with `filter: invert() hue-rotate()` on <html>, which
# also turned the new palette inside out (pale headings, a black frame) and needed counter-filters on every image.
# This build step writes web/bm_cobalt_vx.css: the filter is switched off, and every rule of the page's own
# stylesheets that sets a literal colour gets a light-theme copy with that colour's lightness turned over
# (OKLCH: hue kept, lightness inverted on a curve that lands dark surfaces near white and light text near ink).
# Each copy is the original selector with one fixed prefix, html[data-theme="light"]:not(#vxl):not(z) — the same
# specificity step (1,1,1) for every copy, so among the copies the old cascade order is kept exactly, and each copy
# beats the rule it answers. Token-based colours need no copy: the page's tokens already point at the palette.
import re, sys, math, pathlib
import tinycss2
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from oklch import rgb_to_oklch, oklch_to_rgb

WEB = pathlib.Path(__file__).resolve().parents[2] / 'web'
SHEETS = ['bm_design_v130.css', 'bm_verification_v132.css', 'bm_v139_frame.css', 'bm_v164_pages.css',
          'bm_v164c_verify.css', 'bm_v1c_pages.css', 'bm_phone_fit.css', 'bm_mobile_frame.css']
PRE = 'html[data-theme="light"]:not(#vxl)'
NAMED = {'white': (255, 255, 255), 'black': (0, 0, 0), 'whitesmoke': (245, 245, 245), 'gray': (128, 128, 128), 'grey': (128, 128, 128),
         'silver': (192, 192, 192), 'navy': (0, 0, 128)}
COLOR_PROPS = re.compile(r'^(color|background(-color|-image)?|border(-(top|right|bottom|left|block|inline)(-start|-end)?)?(-color)?|outline(-color)?|'
                         r'box-shadow|text-shadow|fill|stroke|caret-color|text-decoration(-color)?|accent-color|-webkit-text-fill-color|'
                         r'-webkit-text-stroke(-color)?|column-rule(-color)?|filter|scrollbar-color|--[\w-]+)$')

def g(L):            # dark-design lightness -> light-design lightness
    return max(.12, min(1.0, 1 - .85 * (max(L, 0) ** 1.6)))

def _hls_s(rgb):
    r, g, b = (x / 255 for x in rgb); mx, mn = max(r, g, b), min(r, g, b); l = (mx + mn) / 2
    if mx == mn: return l, 0.0
    d = mx - mn
    return l, (d / (2 - mx - mn) if l > .5 else d / (mx + mn))

def untint(rgb):
    # the app keeps no plain gray or black (dark and mid tones always carry a little navy): lift the chroma until it reads tinted
    l, s = _hls_s(rgb)
    if not (.012 < l < .63) or s >= .15: return rgb
    L, C, h = rgb_to_oklch(*rgb)
    if C < .012: h = 262.0
    c = max(C, .01)
    out = rgb
    while c < .09:
        out = oklch_to_rgb(L, c, h)
        if _hls_s(out)[1] >= .15: break
        c += .003
    return out

def turn(rgb, shadow=False):
    n, k = _turn(rgb, shadow)
    return untint(n), k

def _turn(rgb, shadow=False):
    L, C, h = rgb_to_oklch(*rgb)
    if shadow and L < .32:
        return (5, 10, 24), .35          # a dark shadow stays a shadow (navy, lighter)
    if C >= .08 and not shadow:
        # a real colour (a status, a chart mark, an accent): mid tones stay, bright ones darken a little, dark ones lighten —
        # so amber stays amber and a chart keeps its hues on white (a full turn-over made them brown and murky)
        L2 = L if .42 <= L <= .6 else (.6 - (L - .6) * .5 if L > .6 else .42 + (.42 - L) * 1.2)
        if 55 <= h <= 105: L2 = max(L2, .62)      # amber and yellow go brown when dark: keep them light enough to read as amber
        return oklch_to_rgb(L2, C, h), 1.0
    L2 = g(L)
    k = .25 if L2 > .8 else max(.25, min(1.0, 1 - (L2 - .55) * 3))   # a dark tint turned light keeps little of its colour
    return oklch_to_rgb(L2, C * k, h), (.5 if shadow else 1.0)

def fmt(rgb, a):
    if a is None or a >= .999: return '#%02x%02x%02x' % rgb
    a = round(a, 3)
    return 'rgba(%d,%d,%d,%s)' % (rgb + (('%g' % a),))

def parse_num(tok):
    return tok.value if tok.type in ('number', 'percentage', 'dimension') else None

def map_tokens(tokens, shadow, changed):
    out = []
    for t in tokens:
        if t.type == 'hash':
            h = t.value
            if re.fullmatch(r'[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8}', h):
                hh = ''.join(c * 2 for c in h) if len(h) in (3, 4) else h
                rgb = (int(hh[0:2], 16), int(hh[2:4], 16), int(hh[4:6], 16))
                a = int(hh[6:8], 16) / 255 if len(hh) == 8 else None
                n, k = turn(rgb, shadow)
                changed[0] += 1
                out.append(tinycss2.parse_component_value_list(fmt(n, (a if a is not None else 1) * k if (a is not None or k < 1) else None))[0])
                continue
        if t.type == 'ident' and t.lower_value in NAMED:
            n, k = turn(NAMED[t.lower_value], shadow)
            changed[0] += 1
            out.append(tinycss2.parse_component_value_list(fmt(n, k if k < 1 else None))[0])
            continue
        if t.type == 'function' and t.lower_name in ('rgb', 'rgba'):
            nums = [x for x in t.arguments if x.type in ('number', 'percentage')]
            if len(nums) >= 3 and all(x.type == 'number' for x in nums[:3]):
                rgb = tuple(max(0, min(255, round(x.value))) for x in nums[:3])
                a = None
                if len(nums) >= 4:
                    a = nums[3].value / 100 if nums[3].type == 'percentage' else nums[3].value
                n, k = turn(rgb, shadow)
                changed[0] += 1
                out.append(tinycss2.parse_component_value_list(fmt(n, (a if a is not None else 1) * k if (a is not None or k < 1) else None))[0])
                continue
        if t.type == 'function':
            t.arguments = map_tokens(t.arguments, shadow or t.lower_name == 'drop-shadow', changed)
        out.append(t)
    return out

def split_selectors(prelude):
    out, depth, cur = [], 0, ''
    for ch in prelude:
        if ch in '([': depth += 1
        elif ch in ')]': depth -= 1
        if ch == ',' and depth == 0: out.append(cur.strip()); cur = ''
        else: cur += ch
    if cur.strip(): out.append(cur.strip())
    return out

DARK = re.compile(r'data-theme\s*=\s*["\']?dark', re.I)
def prefix(sel):
    s = sel.strip()
    if not s or DARK.search(s): return None
    if '::-webkit-scrollbar' in s: pass
    m = re.match(r'^(html|:root)((?:\[[^\]]*\]|:[\w-]+(?:\([^)]*\))?|#[\w-]+|\.[\w-]+)*)(.*)$', s, re.S)
    if m:
        head, quals, rest = m.group(1), m.group(2), m.group(3)
        # the html compound keeps its own qualifiers; ours go in front of them
        if head == ':root':
            return 'html[data-theme="light"]:not(#vxl):root' + quals + rest
        return 'html[data-theme="light"]:not(#vxl):not(z)' + quals + rest
    if re.match(r'^html\b', s): return None
    return PRE + ' ' + s

def walk(nodes, media, out, stats):
    for n in nodes:
        if n.type == 'qualified-rule':
            sels = [prefix(x) for x in split_selectors(tinycss2.serialize(n.prelude))]
            sels = [x for x in sels if x]
            if not sels: continue
            decls = tinycss2.parse_declaration_list(n.content, skip_comments=True, skip_whitespace=True)
            got = []
            for d in decls:
                if d.type != 'declaration' or not COLOR_PROPS.match(d.lower_name): continue
                ch = [0]
                shadow = d.lower_name in ('box-shadow', 'text-shadow')
                vals = map_tokens(list(d.value), shadow, ch)
                # every colour declaration is copied (turned over when it holds a literal colour, as it is when it does not:
                # transparent, none, var(), currentColor) — so a copy never beats a more specific rule that had no colour to copy
                stats['decl'] += 1
                got.append('%s:%s%s' % (d.name, tinycss2.serialize(vals).strip(), '!important' if d.important else ''))
            if got:
                rule = ','.join(sels) + '{' + ';'.join(got) + '}'
                for q in reversed(media): rule = q + '{' + rule + '}'
                out.append(rule)
        elif n.type == 'at-rule' and n.lower_at_keyword in ('media', 'supports') and n.content is not None:
            q = '@%s %s' % (n.lower_at_keyword, tinycss2.serialize(n.prelude).strip())
            walk(tinycss2.parse_rule_list(n.content, skip_comments=True, skip_whitespace=True), media + [q], out, stats)

def main():
    html = (WEB / 'invoice_verification.html').read_text(encoding='utf-8')
    inline = ''.join(re.findall(r'<style[^>]*>(.*?)</style>', html, re.S | re.I))
    sources = [('inline <style>', inline)] + [(s, (WEB / s).read_text(encoding='utf-8')) for s in SHEETS]
    out = ['/* BoilerMech 1C88 — the AI check page in the light theme (generated by the build from the page\'s own stylesheets).',
           '   The page used to turn its dark design light with an invert filter; that filter is off now and each rule that',
           '   sets a colour has a light copy here, lightness turned over, hue kept. Linked from invoice_verification.html only. */',
           'html[data-theme="light"]:not(#vxl):not(#vxm){filter:none!important;background:#eef1f5!important;color-scheme:light}',
           'html[data-theme="light"]:not(#vxl):not(#vxm) :is(img,iframe,canvas,video,embed,object,.bmr-seal,.bmr-tag){filter:none!important}']
    stats = {'decl': 0}
    for name, css in sources:
        before = len(out)
        walk(tinycss2.parse_stylesheet(css, skip_comments=True, skip_whitespace=True), [], out, stats)
        print('%-26s %4d rules' % (name, len(out) - before))
    (WEB / 'bm_cobalt_vx.css').write_text('\n'.join(out) + '\n', encoding='utf-8')
    print('declarations', stats['decl'], 'bytes', sum(len(x) + 1 for x in out))

if __name__ == '__main__':
    main()
