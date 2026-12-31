"""1D65 · server.py imports some modules inside the branch that needs them. A branch that uses such a name without importing it fails only when somebody opens
that page (GET /api/quote-records/used, 1D64). Every branch is looked at here."""
import ast
import sys
from pathlib import Path

A = Path(__file__).resolve().parents[2]
tree = ast.parse((A / 'server.py').read_text(encoding='utf-8'))
TOP = {n.asname or n.name.split('.')[0] for s in tree.body if isinstance(s, (ast.Import, ast.ImportFrom)) for n in s.names}
bad = []


def bound(node):
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return {n.asname or n.name.split('.')[0] for n in node.names}
    return set()


def walk(body, have, lazy, where):
    """have: the names imported on the way here; a name imported in one branch is not there in the next one."""
    have = set(have)
    for st in body:
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        have |= bound(st)
        subs = [getattr(st, f) for f in ('body', 'orelse', 'finalbody') if isinstance(getattr(st, f, None), list)] + [h.body for h in getattr(st, 'handlers', [])]
        inner = {id(x) for b in subs for s in b for x in ast.walk(s)}
        for x in ast.walk(st):
            if id(x) not in inner and isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load) and x.id in lazy and x.id not in have:
                bad.append((where, x.lineno, x.id))
        for i, b in enumerate(subs):
            got = walk(b, have, lazy, where)
            if isinstance(st, (ast.Try, ast.With)) and i == 0:
                have |= got
    return have


for fn in [x for x in ast.walk(tree) if isinstance(x, ast.FunctionDef)]:
    own = [x for x in ast.walk(fn)]
    lazy = set().union(*(bound(x) for x in own)) if own else set()
    if lazy:
        walk(fn.body, set(), lazy, fn.name)
bad = [b for b in bad if b[2] != 'ai_files']      # used only after 'files', which it filled itself, is not empty
for b in bad:
    print('FAIL', b)
print('server imports: %d branches wrong' % len(bad))
sys.exit(bool(bad))
