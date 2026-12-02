"""BoilerMech Logistics — run every regression test in tests/ (one command).

    python RUN_ALL_TESTS.py

Python tests run with this folder as the working directory. JavaScript tests need Node.js
(skipped with a note if Node is not installed). Tests that create or delete quotations only
run when BM_V157A_DB_TESTS=1 is set — use that only with a TEST database, never the live one.
"""
import os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TESTS = sorted((ROOT / 'tests').rglob('test_*'), key=lambda t: t.name)   # tests/python, tests/javascript
env = dict(os.environ, PYTHONPATH=str(ROOT) + os.pathsep + str(ROOT / 'backend') + os.pathsep + os.environ.get('PYTHONPATH', ''), PYTHONIOENCODING='utf-8', BM_SUPABASE_SIGNUP=os.environ.get('BM_SUPABASE_SIGNUP', '0'))  # tests never call the real Supabase
# Tests never reach the real Supabase: synthetic public values (the GitHub copy ships empty placeholders)
env.setdefault('SUPABASE_URL', 'https://abcdefghijklmnoptest.supabase.co')
env.setdefault('SUPABASE_PUBLISHABLE_KEY', 'sb_publishable_TestOnlyValue0123456789')
# These tests check the company's own records and source files (app/data, the evidence folders). The public GitHub
# copy has only placeholders, so there they are skipped; on the PC (full data) they run.
NEEDS_COMPANY_DATA = {'test_v130a.py', 'test_v132a.py', 'test_v156a.py', 'test_v157a.py', 'test_v157b.py', 'test_v1c.py',
                      'test_v1c22_invoice_refs.py', 'test_v164a.js', 'test_v1c23_route_km.js'}
fee_file = ROOT / 'data' / 'Audited_Fee_Data.json'
company_data = fee_file.is_file() and fee_file.stat().st_size > 1000 and (ROOT / 'quotation_source_evidence').is_dir()
node = shutil.which('node')
results = []
for t in TESTS:
    if t.name in NEEDS_COMPANY_DATA and not company_data:
        results.append((t.name, 'SKIPPED (needs the company data files — see README)', 0.0))
        continue
    if t.suffix == '.py':
        cmd = [sys.executable, str(t)]
    elif t.suffix == '.js':
        if not node:
            results.append((t.name, 'SKIPPED (Node.js not installed)', 0.0))
            continue
        cmd = [node, str(t)]
    else:
        continue
    start = time.time()
    p = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    last = [l for l in (p.stdout + p.stderr).strip().splitlines() if l.strip()]
    summary = (last[-1] if last else '')[:110]
    results.append((t.name, ('PASS  ' if p.returncode == 0 else 'FAIL  ') + summary, time.time() - start))
    if p.returncode:
        print((p.stdout + p.stderr)[-3000:])
width = max(len(n) for n, _, _ in results)
for name, outcome, secs in results:
    print(f'{name:<{width}}  {secs:5.1f}s  {outcome}')
bad = [n for n, o, _ in results if o.startswith('FAIL')]
skipped = [n for n, o, _ in results if o.startswith('SKIPPED')]
print(f"\n{len(results) - len(bad) - len(skipped)} of {len(results)} test files passed" + (f", {len(skipped)} skipped" if skipped else '') + (f" — FAILED: {', '.join(bad)}" if bad else ''))
sys.exit(1 if bad else 0)
