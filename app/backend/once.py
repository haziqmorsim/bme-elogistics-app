"""1D21 · the connection drops just when somebody presses Save: the server has kept the record, its answer never arrives, and the person presses Save
again. The second time made a second work order, delivery or quotation; a change of a record was refused as "somebody else changed it".

- The page gives the form of a new record a number of its own (newId). It becomes the number of the record, so the same form sent again finds the
  record it made and is a change of it.
- Every open page has a number of its own too (the header X-BM-Tab, bm_session.js). A record remembers which page saved it, and when. A page that is
  behind may go on when nothing was written since that save of its own: nobody else changed anything in between."""
import hashlib
import re


def new_id(data):
    """The number the page gave the form of a new record, or ''."""
    v = str(data.get('newId') or '') if isinstance(data, dict) else ''
    return v.lower() if re.fullmatch(r'[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}', v) else ''


def _tab(actor, at):
    v = str((actor or {}).get('_tab') or '')
    return hashlib.sha256(v.encode()).hexdigest()[:16] + '@' + str(at) if at and re.fullmatch(r'[A-Za-z0-9-]{16,60}', v) else ''


def mine(rec, actor, at=None):
    """True when this very page saved the record last, and nothing was written since. at: when the record was changed last."""
    t = _tab(actor, at or (rec or {}).get('updatedAt'))
    return bool(t) and isinstance(rec, dict) and rec.get('savedTab') == t


def stamp(rec, actor, at=None):
    """Remembers which page saves the record, at the time it is saved."""
    t = _tab(actor, at or rec.get('updatedAt'))
    if t:
        rec['savedTab'] = t
    else:
        rec.pop('savedTab', None)
    return rec
