"""1C43 · Problems seen in the browsers: a script error a person met while using BoilerMech is sent here (at most a
few per page), kept with the page, the place in the code and the role of the person — never what they typed — and
shown to administrators under Users → Problems seen in browsers. The same error on the same day is counted, not
stored again. At most 1,000 kept."""
import datetime
import hashlib
import re

import db_backend as db
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
TABLE = ('CREATE TABLE IF NOT EXISTS bm_client_errors (id TEXT PRIMARY KEY, day TEXT NOT NULL, first_at TEXT NOT NULL, last_at TEXT NOT NULL, '
         'count INTEGER NOT NULL DEFAULT 1, page TEXT NOT NULL, view TEXT NOT NULL, message TEXT NOT NULL, source TEXT NOT NULL, '
         'line INTEGER NOT NULL DEFAULT 0, col INTEGER NOT NULL DEFAULT 0, stack TEXT NOT NULL, role TEXT NOT NULL, build TEXT NOT NULL, agent TEXT NOT NULL)')
KEEP = 1000
_EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+')
_LONGNUM = re.compile(r'\b\d{6,}\b')


def _clean(v, n):
    s = re.sub(r'\s+', ' ', str(v if v is not None else '')).strip()[:n]
    return _LONGNUM.sub('#', _EMAIL.sub('<e-mail>', s))


def _int(v):
    try:
        return max(0, min(10 ** 7, int(v)))
    except (TypeError, ValueError):
        return 0


def record(data, user):
    """One error from a browser. Returns {'ok': True, 'id': …} (the same id for the same error on the same day)."""
    if not isinstance(data, dict):
        raise ValueError('Invalid report')
    msg = _clean(data.get('message'), 400)
    if not msg:
        raise ValueError('No message')
    src = _clean(re.sub(r'^https?://[^/]+', '', str(data.get('source') or '')), 200)
    page = _clean(re.sub(r'^https?://[^/]+', '', str(data.get('page') or '')).split('?')[0], 120)
    view = _clean(data.get('view'), 40)
    line, col = _int(data.get('line')), _int(data.get('col'))
    stack = _clean(re.sub(r'https?://[^/\s)]+', '', str(data.get('stack') or '')), 1500)
    now = datetime.datetime.now(datetime.timezone.utc)
    day = now.date().isoformat()
    at = now.isoformat(timespec='seconds')
    role = _clean((user or {}).get('role'), 20)
    ident = hashlib.sha1(('%s|%s|%s|%s|%s' % (day, msg, src, line, page)).encode('utf-8')).hexdigest()[:24]
    with db.connect(DB, timeout=10) as c:
        c.execute(TABLE)
        row = c.execute('SELECT count FROM bm_client_errors WHERE id=?', (ident,)).fetchone()
        if row:
            c.execute('UPDATE bm_client_errors SET count=count+1, last_at=? WHERE id=?', (at, ident))
        else:
            c.execute('INSERT INTO bm_client_errors(id,day,first_at,last_at,count,page,view,message,source,line,col,stack,role,build,agent) '
                      'VALUES(?,?,?,?,1,?,?,?,?,?,?,?,?,?,?)',
                      (ident, day, at, at, page, view, msg, src, line, col, stack, role, _clean(data.get('build'), 40), _clean(data.get('agent'), 160)))
            n = c.execute('SELECT COUNT(*) FROM bm_client_errors').fetchone()[0]
            if n > KEEP:
                old = c.execute('SELECT id FROM bm_client_errors ORDER BY last_at ASC LIMIT ?', (n - KEEP,)).fetchall()
                for (oid,) in old:
                    c.execute('DELETE FROM bm_client_errors WHERE id=?', (oid,))
        c.commit()
    return {'ok': True, 'id': ident}


def recent(limit=200):
    with db.connect(DB, timeout=10) as c:
        c.execute(TABLE)
        rows = c.execute('SELECT id,day,first_at,last_at,count,page,view,message,source,line,col,stack,role,build,agent '
                         'FROM bm_client_errors ORDER BY last_at DESC LIMIT ?', (int(limit),)).fetchall()
    keys = ('id', 'day', 'firstAt', 'lastAt', 'count', 'page', 'view', 'message', 'source', 'line', 'col', 'stack', 'role', 'build', 'agent')
    return [dict(zip(keys, r)) for r in rows]


def clear():
    with db.connect(DB, timeout=10) as c:
        c.execute(TABLE)
        c.execute('DELETE FROM bm_client_errors')
        c.commit()
    return {'ok': True}
