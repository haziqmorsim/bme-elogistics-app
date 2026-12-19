# BoilerMech 1C88 — builds web/bm_cobalt.css (the "Cobalt" design layer) from the readable parts in ./parts.
# {P} = a prefix that outranks every older layer (5 ids), {D} = the same in the dark theme, {L} = in the light theme;
# {PP} / {DD} / {LL} add one more id for the few rules that answer a five-id rule of an older layer.
# Run:  python3 tools/cobalt/gen.py   (then python3 tools/cobalt/vxlight.py when the AI check page's own stylesheets change)
import pathlib
HERE = pathlib.Path(__file__).resolve().parent
APP = HERE.parents[1]
P = 'html:not(#c8a):not(#c8b):not(#c8c):not(#c8d):not(#c8e)'
D = 'html[data-theme="dark"]:not(#c8a):not(#c8b):not(#c8c):not(#c8d):not(#c8e)'
L = 'html:not([data-theme="dark"]):not(#c8a):not(#c8b):not(#c8c):not(#c8d):not(#c8e)'
PP, DD, LL = P + ':not(#c8f)', D + ':not(#c8f)', L + ':not(#c8f)'
css = '\n'.join(f.read_text(encoding='utf-8') for f in sorted((HERE / 'parts').glob('*.css')))
css = css.replace('{PP}', PP).replace('{DD}', DD).replace('{LL}', LL).replace('{P}', P).replace('{D}', D).replace('{L}', L)
out = APP / 'web' / 'bm_cobalt.css'
out.write_text(css, encoding='utf-8')
print(out, len(css), 'bytes')
