#!/usr/bin/env python3
"""A database of its own, its login and its tables (deployment guide, steps C3 and C8), as an administrator:

    make_database.py [<.env of the app> <folder with 001-create-tables.sql>]        (without: this app)

Can be run again: what is there is kept, and the login gets the password that is in the .env. The login may read and write
rows of this one database, nothing more."""
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sql_admin  # noqa: E402
import engine  # noqa: E402


def main():
    if len(sys.argv) == 3:
        c, files = engine.read_env(sys.argv[1]), Path(sys.argv[2])
        if any(not c.get(k) or c[k].startswith('<') for k in ('DB_NAME', 'DB_USER', 'DB_PASSWORD')):
            raise SystemExit('The .env file is not complete: DB_NAME, DB_USER, DB_PASSWORD')
    else:
        c, files = engine.settings(), HERE.parent / 'db' / 'migrations'
    db, user, word = c['DB_NAME'], c['DB_USER'], c['DB_PASSWORD']
    if not re.fullmatch(r'[a-z][a-z0-9_]{2,60}', db) or not re.fullmatch(r'[a-z][a-z0-9_]{2,60}', user):
        raise SystemExit('DB_NAME and DB_USER must be plain lower-case names')
    literal = "N'" + word.replace("'", "''") + "'"
    cx = sql_admin.connect(c, 'master', autocommit=True)
    cur = cx.cursor()
    cur.execute("SELECT CAST(SERVERPROPERTY('ProductVersion') AS NVARCHAR(50)),CAST(SERVERPROPERTY('IsIntegratedSecurityOnly') AS INT),IS_SRVROLEMEMBER('sysadmin')")
    version, windows_only, admin = cur.fetchone()
    if not admin:
        raise SystemExit('Your login is not an administrator of SQL Server. Ask IT to add it (sysadmin), or let them run this file.')
    if int(version.split('.')[0]) < 15:
        raise SystemExit('SQL Server %s is too old: 2019 or later is needed' % version)
    if windows_only:
        raise SystemExit('SQL Server lets in only Windows logins. IT must turn on "SQL Server and Windows Authentication mode" (guide, step C0) and restart it.')
    cur.execute('SELECT DB_ID(?)', (db,))
    fresh = cur.fetchone()[0] is None
    if fresh:
        cur.execute('CREATE DATABASE [%s]' % db)
    cur.execute('SELECT SUSER_ID(?)', (user,))
    if cur.fetchone()[0] is None:
        cur.execute('CREATE LOGIN [%s] WITH PASSWORD=%s,DEFAULT_DATABASE=[%s],CHECK_POLICY=ON,CHECK_EXPIRATION=OFF' % (user, literal, db))
    else:
        cur.execute('ALTER LOGIN [%s] WITH PASSWORD=%s' % (user, literal))
    cx.close()
    cx = sql_admin.connect(c, db, autocommit=True)
    cur = cx.cursor()
    cur.execute('SELECT USER_ID(?)', (user,))
    if cur.fetchone()[0] is None:
        cur.execute('CREATE USER [%s] FOR LOGIN [%s]' % (user, user))
    for role in ('db_datareader', 'db_datawriter'):
        cur.execute('ALTER ROLE %s ADD MEMBER [%s]' % (role, user))
    if not os.environ.get('BM_TEST_SQL_ADMIN'):          # the nightly copy is made by the Task Scheduler, as SYSTEM: it may copy, nothing more
        cur.execute("IF SUSER_ID(N'NT AUTHORITY\\SYSTEM') IS NULL CREATE LOGIN [NT AUTHORITY\\SYSTEM] FROM WINDOWS")
        cur.execute("IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE sid=SUSER_SID(N'NT AUTHORITY\\SYSTEM')) CREATE USER [NT AUTHORITY\\SYSTEM] FOR LOGIN [NT AUTHORITY\\SYSTEM]")
        cur.execute('ALTER ROLE db_backupoperator ADD MEMBER [NT AUTHORITY\\SYSTEM]')
    cur.execute("SELECT COUNT(*) FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo')")
    if not cur.fetchone()[0]:
        sql_admin.run_file(cur, files / '001-create-tables.sql')
    cur.execute("SELECT COUNT(*) FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo')")
    n = cur.fetchone()[0]
    cx.close()
    print('SQL Server %s: %s %s, %d tables, the login %s may read and write rows' % (version, db, 'made' if fresh else 'was there', n, user))
    return 0


if __name__ == '__main__':
    sys.exit(main())
