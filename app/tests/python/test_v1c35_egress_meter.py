"""1C35: built-in Supabase traffic meter, and the unused fee-list rebuild is off by default. TEST database only."""
import os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
passed = failed = 0
def check(name, ok, detail=''):
    global passed, failed
    if ok: passed += 1
    else: failed += 1; print('FAIL', name, detail)
if os.environ.get('BM_V157A_DB_TESTS') != '1':
    print('V1C35 EGRESS METER TESTS: 0 passed, 0 failed (TEST database not enabled)'); sys.exit(0)
import db_backend as db
db.meter_set('GET /api/sample/:id')
with db.connect(timeout=10) as c:
    c.execute('CREATE TABLE IF NOT EXISTS bm_meter_probe (id INTEGER PRIMARY KEY, payload TEXT)')
    c.execute('DELETE FROM bm_meter_probe'); c.execute("INSERT INTO bm_meter_probe(id,payload) VALUES(1,?)", ('x' * 5000,)); c.commit()
    rows = c.execute('SELECT payload FROM bm_meter_probe WHERE id=1').fetchall()
check('rows still come back unchanged', rows and len(rows[0][0]) == 5000)
key = [k for k in db._METER if 'bm_meter_probe' in k[1]]
check('bytes counted under the page and query', key and db._METER[key[0]][0] >= 5000 and key[0][1].startswith('GET /api/sample/:id | SELECT payload FROM bm_meter_probe WHERE id=?'), list(db._METER)[:3])
db.meter_flush()
with db.connect(timeout=10) as c:
    got = c.execute("SELECT bytes, calls FROM bm_egress_stats WHERE label LIKE '%bm_meter_probe%'").fetchall()
    c.execute('DROP TABLE bm_meter_probe'); c.commit()
check('saved per hour in bm_egress_stats', got and got[0][0] >= 5000 and got[0][1] >= 1, got)
check('memory emptied after saving', not any('bm_meter_probe' in k[1] for k in db._METER))
srv = (ROOT / 'server.py').read_text(encoding='utf-8')
check('admin report', "if url=='/api/admin/egress':" in srv and "user.get('role')!='admin'" in srv.split("if url=='/api/admin/egress':")[1][:600])
check('each request labelled by its path (ids hidden)', "db.meter_set((self.command or '')+' '+re.sub(" in srv)
fl = (ROOT / 'backend' / 'fee_list_live_refresh.py').read_text(encoding='utf-8')
check('fee-list rebuild off unless asked for', "os.environ.get('BM_FEE_LIST_AUTO_REFRESH','0')" in fl)
check('no rebuild when another server already did it', 'if _stored_digest(cx)==digest:' in fl)
print(f'V1C35 EGRESS METER TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
