"""1C30: lists read unchanged payloads from the process, not from the database again (Supabase egress)."""
import os, sqlite3, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend')]
import payload_cache  # noqa: E402

passed = failed = 0
def check(name, ok, detail=''):
    global passed, failed
    if ok: passed += 1
    else: failed += 1; print('FAIL', name, detail)

class Spy:
    def __init__(self, c): self.c, self.sql = c, []
    def execute(self, sql, params=()):
        self.sql.append(sql); return self.c.execute(sql, params)

db = sqlite3.connect(':memory:')
db.execute('CREATE TABLE bm_invoice_verifications (id TEXT PRIMARY KEY, quote_id TEXT, payload TEXT, created_at TEXT, updated_at TEXT)')
for i in range(5):
    db.execute('INSERT INTO bm_invoice_verifications VALUES(?,?,?,?,?)', ('r%d' % i, 'q1' if i < 3 else 'q2', '{"n":%d}' % i, '2026-12-0%d' % (i + 1), 't0'))
c = Spy(db)
got = payload_cache.payloads(c, 'bm_invoice_verifications', order='created_at DESC')
check('first read: all payloads, newest first', got == ['{"n":4}', '{"n":3}', '{"n":2}', '{"n":1}', '{"n":0}'], got)
c.sql.clear()
got = payload_cache.payloads(c, 'bm_invoice_verifications', order='created_at DESC')
check('second read: no payload downloaded', len(got) == 5 and not any('payload FROM' in q and 'LENGTH(payload),payload' in q for q in c.sql), c.sql)
db.execute("UPDATE bm_invoice_verifications SET payload='{\"n\":22}', updated_at='t1' WHERE id='r2'")
c.sql.clear()
got = payload_cache.payloads(c, 'bm_invoice_verifications', 'quote_id=?', ('q1',), 'created_at')
check('a changed row is read again, only it', got == ['{"n":0}', '{"n":1}', '{"n":22}'] and sum('LENGTH(payload),payload' in q for q in c.sql) == 1, (got, c.sql))
db.execute("UPDATE bm_invoice_verifications SET payload='{\"n\":222}' WHERE id='r2'")      # no updated_at, other length
check('a change without updated_at but another length is seen', '{"n":222}' in payload_cache.payloads(c, 'bm_invoice_verifications'))
db.execute("DELETE FROM bm_invoice_verifications WHERE id='r0'")
check('a deleted row disappears', len(payload_cache.payloads(c, 'bm_invoice_verifications')) == 4 and ('bm_invoice_verifications', 'r0') not in payload_cache._CACHE)
try:
    payload_cache.payloads(c, 'users'); check('only known tables', False)
except ValueError:
    check('only known tables', True)
src = (ROOT / 'backend' / 'invoice_verification.py').read_text(encoding='utf-8')
check('overview and lists use the cache', "payload_cache.payloads(conn,'bm_invoice_verifications',order='created_at DESC',limit=1000)" in src and "SELECT payload FROM bm_invoice_verifications ORDER BY" not in src)
print(f'V1C30 PAYLOAD CACHE TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
