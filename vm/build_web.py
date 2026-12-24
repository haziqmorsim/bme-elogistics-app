#!/usr/bin/env python3
"""The pages for the company server, made from app/web: python vm/build_web.py <target folder> [/elogistic]

  · every address gets the app's path (/elogistic/…)
  · scripts written inside a page become files of their own (the server's policy allows only script files of its own address)
  · styles written inside a page become files, a style on an element is set by vm_policy.js, small pictures written inside
    the styles become files: the server's policy is default-src 'self', without exceptions for styles and pictures
  · nothing is asked of the internet: map pictures, place search and road distances from public services are switched off
  · app/web itself is not changed — Vercel goes on using it as it is
Every change that depends on the wording of a page checks that it finds it, and stops the build when it does not."""
import base64
import hashlib
import html as html_mod
import re
import shutil
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB, EXTRA = ROOT / 'app' / 'web', ROOT / 'vm' / 'web'
SKIP = {'excel_unified_records.js', 'sw.js'}


class BuildError(SystemExit):
    pass


def swap(text, old, new, where, count=1):
    if text.count(old) != count:
        raise BuildError('%s: expected %d × “%s”, found %d' % (where, count, old[:70], text.count(old)))
    return text.replace(old, new)


def js_edits(name, t):
    if name == 'bm_pwa.js':
        # no offline copy and no install card on the company server
        t = swap(t, "if('serviceWorker' in navigator && (", "if(false && (", name)
        t = swap(t, "function hidden(){try{", "function hidden(){return true;try{", name)
    if name == 'bm_big_upload.js':
        t = swap(t, r'/^\/api\/(?:invoice|invoice-verification)\/scan$/', r'/^\/@BASE@\/api\/(?:invoice|invoice-verification)\/scan$/', name)
    if name == 'deliveries.js':
        t = swap(t, "'/api/driver/$1/probe.css'", "'/~api/driver/$1/probe.css'", name)      # its own base is already in front
        t = swap(t, r"<script>window.onload=()=>setTimeout(()=>print(),500)<\/script></body></html>`);", "</body></html>`);setTimeout(()=>{try{win.focus();win.print()}catch(_){}},900);", name)
    if name == 'driver.js':
        t = swap(t, "(location.pathname.split('/')[2]||'')", "(location.pathname.split('/')[3]||'')", name)
        t = swap(t, 'onclick="location.reload()"', 'data-vm-do="reload"', name)
        # the photo is opened without an address of its own (the driver is not signed in, so vm_policy.js cannot keep it)
        t = swap(t, "const img=new Image(),u=URL.createObjectURL(file);img.onload=()=>{const k=Math.min(1,1600/Math.max(img.naturalWidth,img.naturalHeight));",
                 "createImageBitmap(file).then(img=>{const k=Math.min(1,1600/Math.max(img.width,img.height));", name)
        t = swap(t, "c.width=Math.round(img.naturalWidth*k);c.height=Math.round(img.naturalHeight*k);", "c.width=Math.round(img.width*k);c.height=Math.round(img.height*k);", name)
        t = swap(t, "c.toBlob(b=>{URL.revokeObjectURL(u);res(b&&(must||b.size<file.size)?b:file)},'image/jpeg',.84)};img.onerror=()=>{URL.revokeObjectURL(u);res(file)};img.src=u})}",
                 "c.toBlob(b=>res(b&&(must||b.size<file.size)?b:file),'image/jpeg',.84)}).catch(()=>res(file))})}", name)
    if name == 'packing_page.js':
        t = swap(t, 'onclick="window.print()"', 'data-vm-print', name)
        t = swap(t, "w.document.open();w.document.write(html);w.document.close();try{w.focus()}catch(e){}return}",
                 "w.document.open();w.document.write(html);w.document.close();try{const pb=w.document.querySelector('[data-vm-print]');if(pb)pb.onclick=()=>w.print();w.focus()}catch(e){}return}", name)
    if name in ('quote_inclusions.js', 'workorders.js'):
        t = swap(t, 'onsubmit="return false"', 'data-vm-nosubmit', name)
    if name == 'bm_places.js':
        i = t.index('tiles+=`<img alt=""')
        t = t[:i] + 'if(false)' + swap(t[i:], 'https://tile.openstreetmap.org/', '', name)      # the map pictures
    if name == 'packing_loadplan.js':
        a = t.index('const src=`importScripts(')
        b = t.index('let w;try{w=new Worker(', a)
        c = t.index('}catch(_){return}', b)
        t = t[:a] + "let w;try{w=new Worker(location.origin+'/packing_deep_worker.js')" + t[c:]
    if name == 'road_km.js':
        t = swap(t, "fetch('https://nominatim.openstreetmap.org/search?format=jsonv2&limit=3&q='+encodeURIComponent(q))", "Promise.reject(Error('no internet on this server'))", name)
        t = swap(t, 'const r=await fetch(base).then(x=>x.json());', "const r={};break;", name)
    if name == 'job_dashboard.js':
        t = swap(t, "querySelector('style.jd-fills')", "querySelector('vm-style.jd-fills')", name)
    if name == 'form_editor.js':
        t = swap(t, "fetch('supplier_form.html',", "fetch('supplier_form_template.html',", name)
        t = swap(t, "$('sfePreview').srcdoc=html;", "$('sfePreview').srcdoc=html.replace(/<script[\\s\\S]*?<\\/script>/gi,'');", name)
    if name == 'auth_bootstrap.js':
        t = swap(t, "!location.pathname.endsWith('/login.html')", "!/\\/login(\\.html)?$/.test(location.pathname)", name)
    return t


def html_edits(name, t):
    t = t.replace('onclick="location.reload()"', 'data-vm-do="reload"')
    if re.search(r'<[^>]+\son[a-z]+\s*=\s*["\']', re.sub(r'<script\b[\s\S]*?</script>', '', t)):
        raise BuildError(name + ': an event handler is still written inside the HTML')
    if name == 'login.html':
        t = swap(t, "location.replace('/index.html?v=1C9'+", "location.replace(window.BMVM.back()||'/index.html?v=1C9'+", name, 2)
        t = swap(t, '</body>', '<script src="/vm_login.js"></script></body>', name)
    if name == 'admin.html':
        t = swap(t, '</body>', '<script src="/vm_admin.js"></script></body>', name)
        t = t.replace('<a href="#supabasePanel">Supabase users</a>', '<a href="#supabasePanel" hidden>Supabase users</a>')
    if name == 'profile.html':
        t = swap(t, '</body>', '<script src="/vm_profile.js"></script></body>', name)
    if name == 'supplier_form.html':
        t = re.sub(r"async function geocode\(q\)\{", "async function geocode(q){throw Error('This server has no internet, so the map search is not available. Type the distance.');", t, count=1)
        t = re.sub(r"async function route\(a,b\)\{", "async function route(a,b){throw Error('Road routing is not available on this server');", t, count=1)
    return t


TAG = re.compile(r'''<!--[\s\S]*?-->|<[a-zA-Z](?:[^"'>]|"[^"]*"|'[^']*')*>''')
PICTURE = re.compile(r'''url\(\s*"(data:image/[^"]+)"\s*\)|url\(\s*'(data:image/[^']+)'\s*\)|url\(\s*(data:image/[^)"']+)\)|(?<=['"])(data:image/(?:png|jpeg|gif|webp);base64,[A-Za-z0-9+/=]{60,})(?=['"])''')
KINDS = {'png': 'png', 'jpeg': 'jpg', 'gif': 'gif', 'webp': 'webp', 'svg+xml': 'svg'}


def pictures(t, dst, base):
    """data:image/… written in a style or a script becomes a file of its own, named after its content."""
    def one(m):
        url = next(g for g in m.groups() if g)
        kind, params, data = re.match(r'data:image/([\w.+-]+)((?:;[^,]*)?),([\s\S]*)', url).groups()
        raw = base64.b64decode(data) if 'base64' in params else urllib.parse.unquote(data).encode('utf-8')
        name = 'vmimg_%s.%s' % (hashlib.sha256(raw).hexdigest()[:12], KINDS[kind])
        (dst / name).write_bytes(raw)
        return '%s/%s' % (base, name) if m.group(4) else 'url("%s/%s")' % (base, name)
    return PICTURE.sub(one, t)


def page_styles(t, p, dst):
    """<style> blocks of a page as files, in their places; style="…" waits for vm_policy.js in data-vs."""
    n = [0]

    def out(m):
        if m.group(0).startswith('<!'):
            return m.group(0)                              # inside a comment (what only Outlook reads)
        attrs, css = m.group(1), m.group(2)
        n[0] += 1
        name = 'page_%s_%d.css' % (p.stem, n[0])
        (dst / name).write_text(css, encoding='utf-8', newline='\n')
        return '<link rel="stylesheet" href="/%s"%s>' % (name, attrs)
    t = re.sub(r'<!--[\s\S]*?-->|<style\b([^>]*)>([\s\S]*?)</style\s*>', out, t)
    return TAG.sub(lambda m: re.sub(r'''("[^"]*"|'[^']*')|(\s)style(\s*=)''', lambda k: k.group(0) if k.group(1) else k.group(2) + 'data-vs' + k.group(3), m.group(0)), t)


def build(target, base='/elogistic'):
    if not re.fullmatch(r'/[a-z0-9-]{1,40}', base):
        raise BuildError('The path must be one short name, for example /elogistic')
    dst = Path(target)
    shutil.rmtree(dst, ignore_errors=True)
    dst.mkdir(parents=True)
    for p in sorted(WEB.iterdir()):
        if p.is_file() and p.name not in SKIP:
            shutil.copyfile(p, dst / p.name)
    for p in sorted(EXTRA.iterdir()):
        shutil.copyfile(p, dst / p.name)
    shutil.copyfile(WEB / 'supplier_form.html', dst / 'supplier_form_template.html')     # as it is: the form suppliers download
    (dst / 'packing_deep_worker.js').write_text(
        "importScripts('packing_lorry.js');\nonmessage=e=>{try{const P=self.BMPackLorry,R=P.optimize(e.data.bx,e.data.F,{ms:30000,deep:true});\n"
        "postMessage({ok:true,groups:R.lorries.map(P.groupOf)})}catch(err){postMessage({ok:false})}};\n", encoding='utf-8')
    names = {p.name for p in dst.iterdir()} | {'index.html', 'sw.js', 'excel_unified_records.js'}
    words = '|'.join(sorted((re.escape(n) for n in names), key=len, reverse=True))
    # "/api/…", "/driver/…" and the files of the app, written after a quote, a bracket or href= / src=
    address = re.compile(r'(?P<q>["\'`(])/(?=(?:api/|driver/|(?:%s)(?=["\'`)?#])))' % words)
    root_link = re.compile(r'(\bhref=")/(")')

    def paths(t):
        t = address.sub(lambda m: m.group('q') + base + '/', t)
        return root_link.sub(r'\1' + base + r'/\2', t)

    pages = [p for p in sorted(dst.glob('*.html')) if p.name != 'supplier_form_template.html']
    for p in sorted(dst.glob('*.js')):
        if (EXTRA / p.name).is_file():
            continue                                       # written for the server: they put the path in front themselves
        t = p.read_text(encoding='utf-8')
        t = paths(js_edits(p.name, t)).replace('@BASE@', base[1:]).replace("'/~api/", "'/api/")
        p.write_text(t, encoding='utf-8', newline='\n')
    for p in sorted(dst.glob('*.webmanifest')):
        t = paths(p.read_text(encoding='utf-8'))
        t = swap(t, '"scope": "/"', '"scope": "%s/"' % base, p.name)
        p.write_text(t, encoding='utf-8', newline='\n')

    # the content hash in every script and style address, and the list for the screens loaded later (as server.py does)
    sys.path.insert(0, str(ROOT / 'vm'))
    import asset_names
    for p in pages:
        t = html_edits(p.name, p.read_text(encoding='utf-8'))
        n = [0]

        def outside(m):
            attrs, body = m.group(1), m.group(2)
            if re.search(r'\bsrc\s*=', attrs):
                return m.group(0)
            if re.search(r'type\s*=\s*["\'](?!text/javascript|module)', attrs):
                return m.group(0)                          # data, not a script
            if not body.strip():
                return ''
            n[0] += 1
            name = 'page_%s_%d.js' % (p.stem, n[0])
            (dst / name).write_text(paths(js_edits(name, body)), encoding='utf-8', newline='\n')
            return '<script%s src="/%s"></script>' % (attrs, name)
        t = re.sub(r'<script\b([^>]*)>([\s\S]*?)</script>', outside, t)
        t = page_styles(t, p, dst)
        shell = '<script src="/vm_shell.js" data-base="%s"></script><script src="/vm_policy.js"></script>' % base
        t, k = re.subn(r'(<head\b[^>]*>)', r'\1' + shell, t, count=1)
        if not k:
            raise BuildError(p.name + ': no <head>')
        p.write_text(t, encoding='utf-8', newline='\n')
    for p in sorted(dst.glob('*.css')) + sorted(dst.glob('*.js')):
        if p.name in ('supplier_form_embedded.js', 'vm_policy.js'):
            continue
        t = p.read_text(encoding='utf-8')
        k = pictures(t, dst, base)
        if k != t:
            p.write_text(k, encoding='utf-8', newline='\n')
    for p in pages:
        t = asset_names.apply(p.read_text(encoding='utf-8'), dst, p.stem)
        t = re.sub(r'(\b(?:src|href)=")/(?!/)(?!%s/)' % re.escape(base[1:]), r'\1' + base + '/', t)
        p.write_text(paths(t), encoding='utf-8', newline='\n')
    check(dst, base)
    return dst


def check(dst, base):
    """What the server's policy and the network would refuse must not be in the result."""
    bad = []
    for p in sorted(dst.iterdir()):
        if p.name in ('supplier_form_template.html', 'supplier_form_embedded.js') or p.suffix not in ('.html', '.js', '.css', '.webmanifest'):
            continue
        t = p.read_text(encoding='utf-8')
        if p.suffix == '.html':
            if re.search(r'<script(?![^>]*\bsrc=)(?![^>]*type=["\']application/)[^>]*>', t):
                bad.append(p.name + ': a script inside the page')
            for u in re.findall(r'\b(?:src|href)="(/[^"/][^"]*)"', t):
                if not u.startswith(base + '/'):
                    bad.append('%s: address without the path: %s' % (p.name, u))
            if re.search(r'<style\b|\sstyle\s*=|["\'(]data:image', t):
                bad.append(p.name + ': a style or a picture inside the page')
            if re.search(r'<(?:script|link|img|iframe)[^>]+(?:src|href)="https?://', t):
                bad.append(p.name + ': something from another site')
        if p.suffix == '.css' and 'data:' in t:
            bad.append(p.name + ': a picture inside a style')
        if p.suffix == '.js':
            for m in re.finditer(r'''(?:fetch|importScripts|open|register|assign|replace)\(\s*["'`](/(?!/)[^"'`]{0,60})''', t):
                if not m.group(1).startswith(base + '/') and not m.group(1).startswith('/ '):
                    bad.append('%s: address without the path: %s' % (p.name, m.group(1)))
            for m in re.finditer(r'''["'`]/api/''', t):
                line = t[max(0, m.start() - 40):m.end() + 30]
                if 'probe.css' not in line and not (EXTRA / p.name).is_file():
                    bad.append('%s: /api/ without the path: %s' % (p.name, line.replace('\n', ' ')))
            for m in re.finditer(r'''\b(?:fetch|src\s*=|importScripts)\(?\s*["'`]https?://[^"'`]{0,60}''', t):
                bad.append('%s: asks the internet: %s' % (p.name, m.group(0)[:90]))
            if re.search(r'\bnew Function\(|(?<![\w.$])eval\(', t):
                bad.append(p.name + ': eval')
    if bad:
        raise BuildError('The pages are not ready for the server:\n  ' + '\n  '.join(bad[:40]))


if __name__ == '__main__':
    out = build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else '/elogistic')
    print('Pages written:', out, len(list(out.iterdir())), 'files')
