"""A connection to this server's SQL Server as the administrator who runs the script (Windows sign-in, like sqlcmd -E)."""
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for _p in (HERE.parent, HERE.parent / 'backend'):
    if (_p / 'engine.py').is_file():
        sys.path.insert(0, str(_p))


def connect(conf, database, autocommit=False):
    import mssql_python as driver
    driver.pooling(enabled=False)
    who = os.environ.get('BM_TEST_SQL_ADMIN', '')          # only for tests on a developer's machine: name:password
    sign = 'UID=%s;PWD={%s}' % tuple(who.split(':', 1)) if who else 'Trusted_Connection=yes'
    try:
        return driver.connect('Server=127.0.0.1,%s;Database={%s};%s;Encrypt=yes;TrustServerCertificate=yes;' % (conf.get('DB_PORT') or 1433, database, sign), autocommit=autocommit)
    except driver.Error as exc:
        raise SystemExit('SQL Server on 127.0.0.1,%s did not let you in as an administrator: %s' % (conf.get('DB_PORT') or 1433, re.sub(r'(?i)pwd=\{.*?\}', '', str(exc))[-300:])) from None


def run_file(cur, path):
    """A .sql file, one part after the other (GO on a line of its own ends a part), as sqlcmd does."""
    for part in re.split(r'(?mi)^\s*GO\s*$', Path(path).read_text(encoding='utf-8')):
        if part.strip():
            cur.execute(part)
            while cur.nextset():
                pass
