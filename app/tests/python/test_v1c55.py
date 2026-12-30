"""1C55 tests: a tidy folded menu, the Excel import back in Data & Analysis, a quote record used straight in the
Quotation editor, a tidy status cell, and scripts / styles named by their content (a deployment downloads only what
changed). Synthetic data only; nothing here writes to a database."""
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
WEB = ROOT / 'web'

passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:400])


def read(name):
    return (WEB / name).read_text(encoding='utf-8')


# ------------------------------------------------------------------ menu
nav = read('left_nav.js')
groups = nav.split('const menuGroups=[')[1].split('];')[0]
data = groups.split("id:'data'")[1].split('}')[0]
admin = groups.split("id:'admin'")[1].split('}')[0]
check('Excel Import Center is in Data & Analysis', "'land'" in data and "'land'" not in admin, groups)
check('Tools & Admin keeps the settings pages', "items:['manage','master']" in admin, admin)
css = read('bm_nav_1c50.css')
tidy = css.split('1C55 · tidy folded rail')[1] if '1C55 · tidy folded rail' in css else ''
check('folded rail: square tiles on one centre line', 'width:42px!important' in tidy and 'margin:1px auto!important' in tidy)
check('folded rail: no scrollbar with arrows', 'scrollbar-width:none' in tidy and '::-webkit-scrollbar{display:none' in tidy)
check('folded rail: short, even group rules', 'width:24px!important' in tidy)
check('folded rail: light account strip, no box', 'background:transparent!important;box-shadow:none!important;width:100%' in tidy)
check('folded rail: Supplier Quotes stays out of the rail', '[data-view="supplier"]){display:none' in tidy)
check('folded rail: a group folded in the menu stays folded (one small tile that opens it)',
      '.bm-nav-group-head[aria-expanded="false"]:not([hidden]){width:42px' in tidy and '.bm-group-hidden,[data-view="supplier"]){display:none' in tidy
      and 'the rail shows every page the account may open' not in css)
check('folded rail: the account strip stays at the bottom', 'margin:auto 0 8px!important' in tidy)
check('full menu: thin quiet scrollbar', '::-webkit-scrollbar-button{display:none' in css)

# ------------------------------------------------------------------ quote record in the Quotation editor
qw = read('quotation_workbench.js')
check('aligner: a "Quote record" source next to paste and upload', 'data-qa-src="record"' in qw and ('>Quote record</button>' in qw or '>Quote Data</button>' in qw))   # 1C89: "Quote Data" — Quote records and Lorry Quotes
check('aligner: records are read from the saved quote records', "api('/../quote-records')" in qw and "r.state==='Valid'" in qw)
check('aligner: this quotation\'s route first', 'fit(b)-fit(a)' in qw and 'near(r.origin,M.origin)&&near(r.destination,M.destination)' in qw and 'const near=(a,b)=>qaSamePlace(a,b)||samePlace(a,b)' in qw)
use = qw.split('function qaUseRecord(')[1].split('\n}')[0]   # 1D22: the whole record, and the load of it this job ships
check('aligner: record lines become the supplier\'s lines', ('QA.lines=(r.lines||[]).map(' in use or 'QA.lines=(r.lines||[]).filter(l=>!l.alt).map(' in use)
      and ('rate:Number(l.rate)>0?Number(l.rate):null' in use or 'rate:!pc&&Number(l.rate)>0' in use
           or ('rate:outRate' in use and "outRate=pc?(pa!=null?pa:null):rate>0&&l.cond!=='incl'&&l.cond!=='tba'?rate:null" in use)))   # 1C87: its rate for this job
check('aligner: a record is not blocked as "already used"', 'QA.sourceOk=true;QA.contentOk=true' in use and 'QA.source=null' in use)
check('aligner: the supplier name comes from the record', "QA.supplierHint=String(r.supplier||'')" in use)
check('aligner: the record\'s SST goes to an empty SST box', "QA.src==='record'&&QA.recordSst&&!(Number(sup.tax)>0)" in qw
      or ("fromRec&&QA.recordSst&&!(Number(sup.tax)>0)" in qw and 'if(replace||!(had>0)){sup.sstAmount=String(sst)' in qw))   # 1C87: as an amount too
check('aligner: search box', "e.target.id==='qaRecFind'" in qw and 'id="qaRecFind"' in qw)
check('aligner: state cleared when opened again', "QA.records=null;QA.ended=null;QA.pickMore=false;QA.recordId='';QA.recordSst=0;" in qw)
# the JavaScript place match the list uses
import subprocess
js = qw.split('const qaKey=')[1].split('async function qaLoadRecords')[0]
out = subprocess.run(['node', '-e', 'const qaKey=' + js + '''
console.log(JSON.stringify([qaSamePlace('Sample Port','SAMPLE PORT'),qaSamePlace('EXAMPLE TOWN','Example Town, Malaysia'),
 qaSamePlace('EXAMPLE TOWN','OTHER CITY'),qaSamePlace('','EXAMPLE TOWN')]))'''], capture_output=True, text=True)
check('aligner: route match by name', out.stdout.strip() == '[true,true,false,false]', out.stdout + out.stderr)

# ------------------------------------------------------------------ status cell
qcss = read('quotation_workbench.css')
check('list: status, review tag and work orders in one cell column', '<div class="q-status-cell">' in qw and '#quoteLibrary .q-status-cell{display:flex;flex-direction:column;align-items:flex-start' in qcss)
check('list: chips the same height', 'height:24px' in qcss.split('.q-status-cell>')[1])
rv = read('bm_review.js')
check('review tag: a drawn clock instead of a text symbol', '◷ Waiting for review</span>' not in rv and 'cy="12" r="8.5"' in rv)

# ------------------------------------------------------------------ content-addressed scripts and styles
import importlib.util
srv = (ROOT / 'server.py').read_text(encoding='utf-8')
src = srv.split('_ASSET_HASHES={}')[1].split('_SW_BUILD=')[0]
ns = {'re': re, 'Path': Path, 'hashlib': __import__('hashlib')}
exec('_ASSET_HASHES={}' + src, ns)
with tempfile.TemporaryDirectory() as d:
    Path(d, 'a.js').write_text('one')
    Path(d, 'b.css').write_text('two')
    html = '<script src="a.js?v=1C50"></script><link href="/b.css"><script src="missing.js?v=1"></script><img src="x.png?v=2">'
    o1 = ns['hash_asset_refs'](html, d)
    check('page: each script / style named by its content', re.search(r'a\.js\?v=1C50\.h[0-9a-f]{8}"', o1) and re.search(r'/b\.css\?v=h[0-9a-f]{8}"', o1), o1)
    check('page: unknown files and pictures unchanged', 'missing.js?v=1"' in o1 and 'x.png?v=2"' in o1, o1)
    Path(d, 'a.js').write_text('one changed')
    st = os.stat(Path(d, 'a.js'))
    os.utime(Path(d, 'a.js'), ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000))
    o2 = ns['hash_asset_refs'](html, d)
    check('page: a changed file gets a new address', o1.split('a.js')[1][:20] != o2.split('a.js')[1][:20] and o1.split('b.css')[1][:20] == o2.split('b.css')[1][:20], (o1, o2))
    check('page: hashing twice keeps one hash', ns['hash_asset_refs'](o2, d) == o2)
check('server: hashed files kept for good on the cloud host', "'private, max-age=31536000, immutable' if (hosted_cache and hashed)" in srv)
check('server: pages are rewritten when served', "if requested.lower().endswith('.html'):" in srv and 'hash_asset_refs(Path(fp).read_text' in srv)
sw = read('sw.js')
check('service worker: hashed files kept across deployments', "k !== HASHED" in sw and 'IS_HASHED.test(' in sw and 'HASHED_MAX' in sw)
check('service worker: rebuilt record file never kept', 'NEVER.test(url.pathname)' in sw)

print(f'test_v1c55: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
