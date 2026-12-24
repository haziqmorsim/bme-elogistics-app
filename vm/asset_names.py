"""Scripts and styles named by their content ("?v=1C90.h1a2b3c4d"), the way app/server.py does it when it sends a page."""
import hashlib
import json
import re
from pathlib import Path

NO_HASH = {'excel_unified_records.js', 'bm_company_data.js'}
REF = re.compile(r'''(\b(?:src|href)=["'])(/?)([\w.-]+\.(?:js|css))(?:\?v=([\w.-]*)(?:&(?:amp;)?[\w.-]+=[\w.-]*)*)?(["'])''')
LOADERS = ('request_view.js', 'packing_view.js', 'delivery_view.js', 'workorder_view.js', 'lorry_view.js')
NAME = re.compile(r'''['"]([\w.-]+\.(?:js|css))(?:\?v=[\w.-]*)?['"]''')


def _hash(name, folder):
    p = Path(folder) / name
    return hashlib.md5(p.read_bytes()).hexdigest()[:8] if p.is_file() else ''


def apply(html, folder, stem):
    def sub(m):
        h = '' if m.group(3) in NO_HASH else _hash(m.group(3), folder)
        if not h:
            return m.group(0)
        token = re.sub(r'(?:^|\.)h[0-9a-f]{8}$', '', m.group(4) or '')
        return '%s%s%s?v=%sh%s%s' % (m.group(1), m.group(2), m.group(3), token + '.' if token else '', h, m.group(5))
    if any(x in html for x in LOADERS):
        names = set()
        for ld in LOADERS:
            names |= set(NAME.findall((Path(folder) / ld).read_text(encoding='utf-8')))
        known = {n: _hash(n, folder) for n in sorted(names) if n not in NO_HASH and n not in LOADERS}
        file = 'page_%s_names.js' % stem
        (Path(folder) / file).write_text('window.BM_AH=' + json.dumps({k: v for k, v in known.items() if v}, separators=(',', ':')) + ';\n', encoding='utf-8', newline='\n')
        i = html.lower().find('</head>')
        html = html[:i] + '<script src="/%s"></script>' % file + html[i:]
    return REF.sub(sub, html)
