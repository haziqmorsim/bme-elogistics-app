"""V1C·16 — approval notifications for AI Verification and Quotation.

When an invoice review or a quotation moves to the next person (user → manager → COO, or back), everyone who must act
gets a notification in the app (the bell in the top bar) and, when an SMTP account is set up in .env.mail, an e-mail.
Nothing is lost when e-mail is not set up: the bell always works, and the sender is offered a ready e-mail draft
(mailto) with the right addresses.

Who is told (1C23 — every step, all through the Power Automate flow of the sender mailbox):
  · the person who must act now gets "Action needed" (manager to check, COO to approve, the user to correct …);
  · the person who pressed the button gets a confirmation (what he did, what happens next);
  · the person who made it hears every step; the other managers hear when a colleague already handled it.
Who also gets an e-mail (1D05): sent to the manager → the user and the managers who can approve it; sent back before the
approval → the user and that manager; an invoice approved by the manager, approved by the COO, or sent back after that (1D85) →
the user, the manager who approved it and the COO; a job approved, reviewed, or an approval taken back → the user, that manager
and every account with the Review right. Everybody else sees it in the bell only.
Only active accounts with access to the module are told; the person who pressed the button only gets the confirmation. When no account has the role yet, the administrators are told instead, so a step never waits unseen.
Never log passwords; e-mail failures are recorded per notification ("failed"), never raised to the person who acted.
"""
import datetime
import json
import os
import re
import threading
import urllib.parse
from pathlib import Path

import db_backend as db
import email_delivery
import email_templates

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
MODULE = {'verification': 'verification', 'quotation': 'quotation'}

# stage → (roles to tell, tell the creator, what it means for them)
ROUTES = {
    'verification': {
        'MANAGER_REVIEW': (('manager',), False, 'waiting for your check'),
        'COO_REVIEW': (('manager',), False, 'waiting for your approval'),   # 1C36: the manager approves
        'WITH_COO': (('coo',), True, 'waiting for your approval'),          # 1D85: then the COO, the last step
        'RETURNED_USER': ((), True, 'returned to you'),
        'RETURNED_MANAGER': (('manager',), False, 'returned to the manager'),
        'COO_APPROVED': (('manager',), True, 'approved by the COO'),
        'COO_REVIEWED': (('manager', 'reviewer'), True, 'reviewed'),
    },
    'quotation': {
        'Manager Review': (('manager',), False, 'waiting for your review'),
        'COO Review': (('coo',), False, 'waiting for your approval'),
        'Manager Approved': ((), True, 'approved by the manager, waiting for the invoice'),
        'Preparing': ((), True, 'returned to you'),
        'Finalized': (('reviewer',), True, 'approved by the manager'),
        'COO Reviewed': (('manager', 'reviewer'), True, 'reviewed'),
    },
}

# 1C23: every step e-mails everyone it concerns, through the Power Automate flow of the sender mailbox:
#   · the person who must act now ("Action needed"),
#   · the person who pressed the button (a confirmation: what he did and what happens next),
#   · the person who made it (status), and the other managers (so two managers never do the same work).
# (kind, new stage, previous stage or '*') →
#   (roles who must act, roles only told, tell the creator, subject for who acts, subject for the others, {who: text})
# who = a role, 'creator', 'actor' or '*'. A text starting with '!' means "you must act now". '{by}' = who pressed.
PLAN = {
    # 1D85 (asked): an invoice: the user checks it, the manager approves it, the COO approves it (the last step), then Journey.
    # A job keeps its two levels (1C36): prepared by, approved by the manager; the COO only reviews it afterwards
    ('verification', 'COO_REVIEW', '*'): (('manager',), (), True, 'waiting for your approval', 'sent to the manager for approval',
        {'manager': '!{by} prepared it. Please approve it (it goes to the COO then) or return it to the user.',
         'creator': 'It was sent to the manager for approval. You will get an e-mail when the manager decides.',
         'actor': 'You sent it to the manager for approval. You will get an e-mail when the manager decides.'}),
    ('verification', 'WITH_COO', '*'): (('coo',), ('manager',), True, 'waiting for your approval', 'approved by the manager, now with the COO',
        {'coo': '!The manager ({by}) approved it. Please approve it, or send it back with the reason.',
         'creator': 'The manager ({by}) approved it. The COO has the last word. You will get an e-mail when the COO decides.',
         '*': 'The manager ({by}) approved it. It is with the COO now. Nothing is needed from you.',
         'actor': 'You approved it. It is with the COO now. You will get an e-mail when the COO decides.'}),
    ('verification', 'COO_APPROVED', '*'): ((), ('manager',), True, 'approved by the COO', 'approved by the COO',
        {'creator': 'The COO ({by}) approved it. Nothing more is needed from you.',
         '*': 'The COO ({by}) approved it. Its fees can go into Journey now.',
         'actor': 'You approved it. Its fees can go into Journey now.'}),
    # 1C52: 'reviewer' = every account with the Review right (User Management → Review records), not only the COO
    ('verification', 'COO_REVIEWED', '*'): ((), ('manager', 'reviewer'), True, 'reviewed by {by}', 'reviewed by {by}',
        {'*': '{by} ({role}) reviewed it. Nothing more is needed.', 'actor': 'You reviewed it. Everyone on it can see your review.'}),
    ('quotation', 'Finalized', '*'): (('reviewer',), ('manager',), True, 'approved by the manager — please review', 'approved and locked by the manager',
        {'reviewer': '!The manager ({by}) approved and locked it. Please open it and press Review.',
         '*': 'The manager ({by}) approved it — it is finalized and locked. Nothing more is needed.',
         'actor': 'You approved it — it is finalized and locked. The reviewers were asked to review it.'}),
    ('quotation', 'COO Reviewed', '*'): ((), ('manager', 'reviewer'), True, 'reviewed by {by}', 'reviewed by {by}',
        {'*': '{by} ({role}) reviewed it. Nothing more is needed.', 'actor': 'You reviewed it. Everyone on it can see your review.'}),
    ('verification', 'MANAGER_REVIEW', '*'): (('manager',), (), True, 'waiting for your check', 'sent to the manager',
        {'manager': '!{by} completed it. Please check it, then approve it (it goes to the COO then) or return it to the user.',
         'creator': 'It was sent to the manager for checking. You will get an e-mail when the manager has checked it.',
         'actor': 'You completed it and sent it to the manager. You will get an e-mail when the manager has checked it.'}),
    # 1D85: sent back while it waits for the COO (by him, or the manager took his approval back): the other of the two is told as well
    ('verification', 'RETURNED_USER', 'WITH_COO'): ((), ('manager', 'coo'), True, 'sent back to you', 'sent back to the user',
        {'creator': '!{by} ({role}) sent it back to you. Please correct it and send it to the manager again. The COO sees it after the manager.',
         '*': '{by} ({role}) sent it back to the user. Nothing is needed from you now.',
         'actor': 'You sent it back to the user. He corrects it, the manager approves it again, then it comes to the COO.'}),
    # 1D05: an approved invoice sent back: everybody who approved it is told as well
    ('verification', 'RETURNED_USER', 'COO_APPROVED'): ((), ('manager', 'coo'), True, 'approved invoice sent back to you', 'approval taken back',
        {'creator': '!{by} ({role}) took the approval back and returned it to you. Please correct it and send it to the manager again.',
         '*': '{by} ({role}) took the approval back and returned it to the user. Nothing is needed from you now.',
         'actor': 'You took the approval back and returned it to the user. He corrects it, then the manager and the COO approve it again.'}),
    ('verification', 'RETURNED_USER', '*'): ((), ('manager',), True, 'returned to you', 'returned to the user',
        {'creator': '!The manager ({by}) returned it to you. Please correct it and send it to the manager again.',
         'manager': '{by} returned it to the user. Nothing is needed from you now.',
         'actor': 'You returned it to the user. You will get an e-mail when it is sent back to the manager.'}),
    ('verification', 'RETURNED_MANAGER', 'COO_REVIEW'): (('manager',), (), True, 'rejected by the COO', 'rejected by the COO',
        {'manager': '!The COO ({by}) rejected it. Please correct it and send it to the COO again, or return it to the user.',
         'creator': 'The COO rejected it and returned it to the manager. The manager will follow up.',
         'actor': 'You rejected it and returned it to the manager. You will get an e-mail when it comes back to you.'}),
    ('verification', 'RETURNED_MANAGER', 'COO_APPROVED'): (('manager',), (), True, 'approval withdrawn by the COO', 'approval withdrawn by the COO',
        {'manager': '!The COO ({by}) withdrew the approval. Please correct it and send it to the COO again.',
         'creator': 'The COO withdrew the approval and returned it to the manager.',
         'actor': 'You withdrew the approval and returned it to the manager.'}),
    ('verification', 'RETURNED_MANAGER', '*'): (('manager',), (), True, 'returned to the manager', 'returned to the manager',
        {'manager': '!It was returned to the manager. Please check it again.',
         'creator': 'It was returned to the manager.', 'actor': 'You returned it to the manager.'}),
    ('quotation', 'Manager Review', '*'): (('manager',), (), True, 'waiting for your review', 'sent to the manager',
        {'manager': '!{by} sent it to you. Please review it, then approve it (this finalizes and locks it) or return it.',
         'creator': 'It was sent to the manager for review. You will get an e-mail when the manager has reviewed it.',
         'actor': 'You sent it to the manager. You will get an e-mail when the manager has reviewed it.'}),
    # 1C23: the manager's approval ends the quotation's own approval; the COO approves the invoice later
    ('quotation', 'Manager Approved', '*'): ((), ('manager',), True, 'approved by the manager', 'approved by the manager — waiting for the invoice',
        {'creator': 'The manager ({by}) approved it. It now waits for the supplier\'s invoice: once the invoice is checked in AI Verification and approved by the COO, this job is finalized and locked.',
         'manager': '{by} approved it. It waits for the invoice. Nothing is needed from you.',
         'actor': 'You approved it. It now waits for the invoice — the COO approves the invoice in AI Verification, and that finalizes and locks this job.'}),
    ('quotation', 'Finalized', 'Manager Approved'): ((), ('manager',), True, 'finalized with the invoice', 'finalized and locked with the approved invoice',
        {'*': 'The COO ({by}) approved the invoice in AI Verification, so this job is now finalized and locked with that supplier. Nothing more is needed.',
         'actor': 'You approved the invoice, so this job is now finalized and locked with that supplier.'}),
    ('quotation', 'COO Review', '*'): (('coo',), ('manager',), True, 'waiting for your approval', 'reviewed by the manager, now with the COO',
        {'coo': '!{by} sent it to you. Please approve (finalize) or reject it.',
         'manager': '{by} sent it to the COO. Nothing is needed from you.',
         'creator': 'The manager ({by}) sent it to the COO for approval. You will get an e-mail when the COO decides.',
         'actor': 'You sent it to the COO. You will get an e-mail when the COO decides.'}),
    ('quotation', 'Preparing', 'COO Review'): ((), ('manager',), True, 'rejected by the COO', 'rejected by the COO',
        {'creator': '!The COO ({by}) rejected it. Please revise it and send it again.',
         'manager': 'The COO ({by}) rejected it and returned it to the person who prepared it.',
         'actor': 'You rejected it and returned it to the person who prepared it.'}),
    # 1D05: an approved and locked job opened again by the manager (a cheaper quotation came in)
    ('quotation', 'Preparing', 'Finalized'): ((), ('manager', 'reviewer'), True, 'approved job sent back to you', 'approval taken back by the manager',
        {'creator': '!The manager ({by}) took the approval back and returned it to you. It can be edited again: please revise it and send it again.',
         '*': '{by} took the approval back and returned it to the person who prepared it. Nothing is needed from you now.',
         'actor': 'You took the approval back and returned it to the person who prepared it. You will get an e-mail when it is sent again.'}),
    ('quotation', 'Preparing', 'Manager Review'): ((), ('manager',), True, 'returned to you by the manager', 'returned by the manager',
        {'creator': '!The manager ({by}) returned it to you. Please revise it and send it again.',
         'manager': '{by} returned it to the person who prepared it. Nothing is needed from you now.',
         'actor': 'You returned it to the person who prepared it. You will get an e-mail when it is sent again.'}),
    ('quotation', 'Preparing', '*'): ((), (), True, 'returned to you', 'returned for revision',
        {'creator': '!It was returned to you. Please revise it and send it again.', 'actor': 'You returned it for revision.'}),
}


def plan(kind, stage, previous=None):
    """The routing of this step, or None when nobody is told."""
    if stage not in ROUTES.get(kind, {}):
        return None
    return PLAN.get((kind, stage, previous or '')) or PLAN.get((kind, stage, '*'))


def todo(texts, person, roles=()):
    """(text, must_act) for one recipient. An administrator standing in for a missing role gets that role's task."""
    why = str(person.get('why') or '')
    if why in ('creator', 'actor'):
        key = why
    elif why in ('sender', 'approver'):          # 1D05: who sent this version, who approved it
        key = 'creator' if why == 'sender' else 'manager'
    elif why.startswith('admin'):
        key = roles[0] if roles else 'creator'
    elif why in ('reviewer', 'manager'):
        key = why       # 1C52 the Review right / 1C91 the Approve right: the step's text, whatever the account's own role
    else:
        key = person.get('role')
    t = texts.get(key) or texts.get('*') or ''
    return t.lstrip('!'), t.startswith('!')


NAME = {'verification': 'Invoice review', 'quotation': 'Job'}   # 1C75: the Quotation module is called Job
_ready = False
_lock = threading.Lock()
SYNC = os.environ.get('BM_ACCOUNT_MAIL_SYNC') == '1' or os.environ.get('BM_HOSTED') == '1'   # tests and hosted (Vercel) mode: send e-mail in the same thread


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def _ensure(conn):
    conn.execute('''CREATE TABLE IF NOT EXISTS bm_notifications (
        id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        user_id BIGINT NOT NULL, kind TEXT NOT NULL, ref_id TEXT NOT NULL, stage TEXT NOT NULL,
        title TEXT NOT NULL, body TEXT NOT NULL, actor_name TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL, read_at TEXT, email_status TEXT NOT NULL DEFAULT 'off')''')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_bm_notifications_user ON bm_notifications(user_id,id)')


def _open(database=None):
    conn = db.connect(database or DB, timeout=15)
    conn.row_factory = db.Row
    return conn


def initialize(database=None):
    global _ready
    with _lock:
        if _ready:
            return
        with _open(database) as conn:
            _ensure(conn)
            conn.commit()
        _ready = True


def _perms(row):
    try:
        return json.loads(row['permissions'] or '{}')
    except (TypeError, ValueError):
        return {}


def _can_see(row, module):
    if row['role'] in ('admin', 'coo'):
        return True
    p = _perms(row)
    return p.get(module, 'edit' if module == 'verification' else 'none') in ('view', 'edit')


def _approver(r):
    """1C91: the Approve right — Manager accounts unless an administrator took it away, or anyone given it (User
    Management → Approve). Administrators are not asked (they stand in when nobody holds it)."""
    if r['role'] == 'admin':
        return False
    level = _perms(r).get('approve')
    return r['role'] == 'manager' if level is None else level == 'edit'


def _is(r, role):
    """1C52: 'reviewer' is every active account with the Review right (administrators are not asked).
    1C91: 'manager' — the approving step — is every account with the Approve right, manager or not."""
    if role == 'manager':
        return _approver(r)
    if role != 'reviewer':
        return r['role'] == role
    if r['role'] == 'admin':
        return False
    return _perms(r).get('review', 'edit' if r['role'] == 'coo' else 'none') == 'edit'


def _role_of(r, roles):
    return next((x for x in roles if _is(r, x)), None)


def _who(rows, person):
    """The account of {'id','name'} from a record's history: by its id, else (older records) the one account of that name."""
    if not isinstance(person, dict):
        return None
    if person.get('id') is not None:
        return next((r for r in rows if str(r['id']) == str(person['id'])), None)
    name = str(person.get('name') or '').strip().casefold()
    hit = [r for r in rows if name and name in (str(r['display_name'] or '').strip().casefold(), str(r['username'] or '').strip().casefold())]
    return hit[0] if len(hit) == 1 else None


def recipients(conn, kind, stage, creator_id=None, actor_id=None, previous=None, include_actor=False, sender=None, approver=None):
    """Who hears about this step: [{id,name,email,role,why}]. why = 'actor' (a confirmation for the person who pressed,
    only with include_actor), 'creator', a role, 'sender' / 'approver' (1D05: of this version, whatever their role), or
    'admin (…)' standing in for a missing person. mail: this step also goes to him by e-mail."""
    route = plan(kind, stage, previous)
    if not route:
        return []
    act, told, creator = route[0], route[1], route[2]
    rows = conn.execute('SELECT id,username,display_name,email,role,permissions,active FROM bm_users').fetchall()
    rows = [r for r in rows if int(r['active'] or 0) == 1]
    out, seen = [], set()

    def add(r, why):
        if r['id'] in seen:
            return
        seen.add(r['id'])
        out.append({'id': r['id'], 'name': r['display_name'] or r['username'], 'email': (r['email'] or '').strip(), 'role': r['role'], 'why': why})

    for r in rows:
        if actor_id is not None and r['id'] == actor_id:
            if include_actor:
                add(r, 'actor')
            else:
                seen.add(r['id'])
    for r in rows:
        k = _role_of(r, act)
        if k and _can_see(r, MODULE[kind]):
            add(r, k)
    creator_found = False
    if creator and creator_id is not None:
        for r in rows:
            if r['id'] == creator_id:
                creator_found = True
                add(r, 'creator')
    sent, passed = _who(rows, sender), _who(rows, approver)
    if creator and sent is not None and _can_see(sent, MODULE[kind]):
        add(sent, 'sender')
    if told and passed is not None and _can_see(passed, MODULE[kind]):
        add(passed, 'approver')
    for r in rows:
        k = _role_of(r, told)
        if k and _can_see(r, MODULE[kind]):
            add(r, k)
    must_creator = not act and creator and '!' in ((route[5].get('creator') or '')[:1])
    missing = (act and not any(o['why'] in act for o in out)) or (must_creator and not creator_found)
    if missing:
        # nobody holds the role yet (or the creator left): the administrators do it instead, so nothing waits unseen
        for r in rows:
            if r['role'] == 'admin' and r['id'] != actor_id:
                add(r, 'admin (no ' + ('/'.join(act) or 'creator') + ' account)')
    # 1D05: the e-mail goes to the people of this record only — see the top of this file
    own = {actor_id, creator_id} | {r['id'] for r in (sent, passed) if r is not None}
    reviewed = stage in ('COO Reviewed', 'COO_REVIEWED')
    for o in out:
        o['mail'] = not o['why'].startswith('admin') and (
            o['id'] in own or o['why'] in act or o['why'] == 'reviewer'
            or o['why'] == 'coo'                                                 # 1D85: the COO is asked to approve, and told when it is sent back
            or reviewed and passed is None and o['why'] == 'manager')          # reviewed before anyone approved it
    return out


# 1D21: the step in words — the notices and e-mails said "Step: COO Review" for an invoice that is with the manager
STEP = {'verification': {'USER_REVIEW': 'Being prepared', 'RETURNED_USER': 'Returned to the user', 'MANAGER_REVIEW': 'With the manager', 'COO_REVIEW': 'With the manager', 'WITH_COO': 'With the COO',
                         'RETURNED_MANAGER': 'Returned to the manager', 'COO_APPROVED': 'Approved', 'COO_REVIEWED': 'Reviewed'},
        'quotation': {'Preparing': 'Returned for changes', 'Manager Review': 'With the manager', 'COO Review': 'With the COO', 'Manager Approved': 'Approved, waiting for the invoice',
                      'Finalized': 'Approved and locked', 'COO Reviewed': 'Reviewed'}}


def _label(kind, info):
    """1C75: a job is named by its number as people see it (J-12 — kept as Q-12, see job_numbers)."""
    label = info.get('label') or NAME[kind]
    if kind == 'quotation':
        import job_numbers
        label = job_numbers.text(label)
    return label


def _texts(kind, stage, info, actor_name, previous=None):
    route = plan(kind, stage, previous)
    label = _label(kind, info)
    title = f"{NAME[kind]} {label} — {route[4]}"
    lines = [f"{NAME[kind]}: {label}"]
    for k, v in (('Supplier', info.get('supplier')), ('Project', info.get('project')), ('Amount', info.get('amount'))):
        if v:
            lines.append(f'{k}: {v}')
    lines.append(f'Step: {STEP.get(kind, {}).get(stage) or stage.replace("_", " ").capitalize()}')
    lines.append(f'By: {actor_name}')
    if info.get('reason'):
        lines.append('Note: ' + re.sub(r'(?<=[.!?:;,])\s*\n\s*', ' ', str(info['reason']).strip()).replace('\n', '; '))      # 1D72: a reason on each line of the box
    if info.get('left'):
        lines.append(f'Work order still there: {info["left"]} — cancel it if the supplier changes')
    return title, '\n'.join(lines)


def _title_for(kind, info, route, act):
    return f"{NAME[kind]} {_label(kind, info)} — {route[3] if act else route[4]}"


def deep_link(base, kind, ref_id):
    base = (base or '').rstrip('/')
    return f'{base}/index.html#open={kind}:{ref_id}' if base else ''


def notify(kind, ref_id, stage, actor, info=None, creator_id=None, base_url='', database=None):
    """Record the notifications and send the e-mails (in the background). Returns a summary for the person who acted:
    {'stage','recipients':[{name,role,email,emailStatus}],'mail': configured, 'mailto': draft link or ''}."""
    info = dict(info or {})
    previous = str(info.pop('from', '') or '') or None
    route = plan(kind, stage, previous)
    if not route:
        return {'stage': stage, 'recipients': [], 'mail': email_delivery.configured(), 'mailto': ''}
    initialize(database)
    actor = actor or {}
    actor_name = str(actor.get('displayName') or actor.get('username') or 'Someone')[:120]
    role_name = {'user': 'User', 'manager': 'Manager', 'coo': 'COO', 'admin': 'Administrator'}.get(actor.get('role'), actor.get('role') or '')
    title, body = _texts(kind, stage, info, actor_name, previous)
    title = title.replace('{by}', actor_name)
    link = deep_link(base_url, kind, ref_id)
    mail = email_delivery.configured()
    with _open(database) as conn:
        _ensure(conn)
        people = recipients(conn, kind, stage, creator_id, actor.get('id'), previous, include_actor=True, sender=info.get('sender'), approver=info.get('approver'))
        ids = []
        for p in people:
            # 1C26: an administrator standing in for a missing role is told in BoilerMech only, not by e-mail (1D05: so is
            # everybody who is not one of the record's own people at this step)
            status = 'in BoilerMech only' if not p['mail'] else (('queued' if mail else 'off') if p['email'] else 'no e-mail')
            p['emailStatus'] = status
            p['todo'], p['act'] = todo(route[5], p, route[0])
            p['todo'] = p['todo'].replace('{by}', actor_name).replace('{role}', role_name)
            if status != 'queued':   # 1D21: no e-mail goes to this person — the notice said "You will get an e-mail …"
                p['todo'] = p['todo'].replace('You will get an e-mail when', 'You will be told here when')
            p['title'] = _title_for(kind, info, route, p['act']).replace('{by}', actor_name)
            text = (('To do: ' if p['act'] else '') + p['todo'] + '\n' if p['todo'] else '') + body
            cur = conn.execute('''INSERT INTO bm_notifications(user_id,kind,ref_id,stage,title,body,actor_name,created_at,email_status)
                VALUES(?,?,?,?,?,?,?,?,?) RETURNING id''', (p['id'], kind, str(ref_id), stage, p['title'][:300], text[:3000], actor_name, now(), status))
            row = cur.fetchone()
            ids.append(row[0] if row else None)
        conn.commit()
    if mail:
        jobs = [(nid, p) for nid, p in zip(ids, people) if p['email'] and p['mail']]
        if jobs:
            run = lambda: _send_all(jobs, title, body, link, database, kind)
            if SYNC:
                run()
            else:
                threading.Thread(target=run, daemon=True, name='bm-notify-mail').start()
    others = sorted((p for p in people if p['why'] != 'actor'), key=lambda p: not p['act'])   # who must act first
    to = [p['email'] for p in others if p['email'] and p['mail']]
    mailto = ''
    if to and not mail:
        mailto = 'mailto:' + ','.join(urllib.parse.quote(a, safe='@.') for a in to) + '?' + urllib.parse.urlencode(
            {'subject': 'BoilerMech · ' + title, 'body': body + ('\n\nOpen: ' + link if link else '')}, quote_via=urllib.parse.quote)
    return {'stage': stage, 'mail': mail, 'mailto': mailto,
            'recipients': [{'name': p['name'], 'role': p['role'], 'why': p['why'], 'email': p['email'], 'emailStatus': p['emailStatus'],
                            'mustAct': p['act']} for p in others],
            'you': next(({'email': p['email'], 'emailStatus': p['emailStatus']} for p in people if p['why'] == 'actor'), None)}


def _button(p, kind):
    if not p.get('act'):
        return 'Open in BoilerMech'
    if p.get('why') == 'reviewer':
        return 'Open to review'                     # 1C36/1C52: reviewers only review
    if 'approve' in p.get('todo', ''):
        return 'Open to approve or return'          # the manager, and for an invoice the COO (1D85)
    if p.get('role') == 'coo':
        return 'Open to review'
    return 'Open and check it' if kind == 'verification' else 'Open the job'


def _send_all(jobs, title, body, link, database=None, kind='verification'):
    for nid, p in jobs:
        status = 'sent'
        try:
            t = p.get('title') or title
            subject = ('Action needed · ' if p.get('act') else 'BoilerMech · ') + t
            try:
                designed = email_templates.notice(p['name'], t, body, link, todo=p.get('todo', ''), act=p.get('act', False),
                                                  button_text=_button(p, kind))
            except Exception:   # noqa: BLE001 — the plain text still goes
                designed = None
            email_delivery.send_notice(p['email'], subject,
                                       f"Hello {p['name']},\n\n" + (p.get('todo', '') + '\n\n' if p.get('todo') else '') + f"{body}\n\n"
                                       + (f'{_button(p, kind)}: {link}\n\n' if link else '')
                                       + ('You get this e-mail as a confirmation of the step you just completed.' if p.get('why') == 'actor'
                                          else 'You get this e-mail because a BoilerMech approval step is waiting for you or changed.'), designed,
                                       kind='approval · ' + ('AI Verification' if kind == 'verification' else 'Quotation'))
        except Exception:   # noqa: BLE001 — a failed e-mail must never break the approval itself
            status = 'failed'
        try:
            with _open(database) as conn:
                conn.execute('UPDATE bm_notifications SET email_status=? WHERE id=?', (status, nid))
                conn.commit()
        except Exception:   # noqa: BLE001
            pass


def list_for(user_id, limit=30, database=None, known=''):
    """1C33: the bell asks every 90 s with the fingerprint it already has; when nothing changed only {'same': True} goes
    back (a few bytes instead of 30 notifications — Supabase egress)."""
    initialize(database)
    with _open(database) as conn:
        fp = conn.execute("SELECT COUNT(*) || ':' || COALESCE(MAX(id),0) || ':' || COUNT(read_at) || ':' || COALESCE(MAX(read_at),'') || ':' || "
                          "COALESCE(MAX(email_status),'') FROM bm_notifications WHERE user_id=?", (user_id,)).fetchone()[0]
        fp = str(fp)
        if known and known == fp:
            return {'same': True, 'v': fp}
        rows = conn.execute('''SELECT id,kind,ref_id,stage,title,body,actor_name,created_at,read_at,email_status FROM bm_notifications
            WHERE user_id=? ORDER BY id DESC LIMIT ?''', (user_id, int(limit))).fetchall()
        unread = conn.execute('SELECT COUNT(*) FROM bm_notifications WHERE user_id=? AND read_at IS NULL', (user_id,)).fetchone()[0]
        try:
            me = conn.execute('SELECT role,permissions FROM bm_users WHERE id=?', (user_id,)).fetchone()
        except Exception:   # noqa: BLE001 — no account table: every to-do stays open
            me = None
    role = (me['role'] if me else '') or ''
    reviewer = bool(me) and _is(me, 'reviewer')   # 1C52: the Review right
    approver = bool(me) and _approver(me)        # 1C91: the Approve right
    items = [{'id': r['id'], 'kind': r['kind'], 'refId': r['ref_id'], 'stage': r['stage'], 'title': r['title'], 'body': r['body'],
              'by': r['actor_name'], 'at': r['created_at'], 'read': bool(r['read_at']), 'email': r['email_status']} for r in rows]
    seen = set()
    for x in items:   # newest first
        key = (x['kind'], x['refId'])
        later = key in seen
        seen.add(key)
        x['todo'] = todo_state(x, role, later, reviewer, approver)
        if x['todo'] == 'rules':
            x['todoBy'] = ' / '.join({'reviewer': 'a reviewer'}.get(a, a) for a in (PLAN.get((x['kind'], x['stage'], '*')) or ((),))[0]) or 'someone else'
    return {'items': items, 'unread': int(unread or 0), 'mail': email_delivery.configured(), 'v': fp}


def todo_state(item, role, later=False, reviewer=None, approver=None):
    """1C41: is the "To do" of this notice still for this person? None (no to-do), 'open', 'moved' (a newer notice
    about the same invoice or quotation came after it) or 'rules' (the step is someone else's under today's approval
    steps — e.g. a COO "please approve" from before 1C36, when the manager became the approver).
    1C52 reviewer: has this account the Review right (None: the default — COO accounts have it).
    1C91 approver: has this account the Approve right (None: the default — Manager accounts have it)."""
    if reviewer is None:
        reviewer = role == 'coo'
    if approver is None:
        approver = role == 'manager'
    if not str(item.get('body') or '').startswith('To do:'):
        return None
    if later:
        return 'moved'
    route = PLAN.get((item.get('kind'), item.get('stage'), '*'))
    if route and role != 'admin':
        act, texts = route[0], route[5]
        creator_acts = str(texts.get('creator') or '').startswith('!')
        mine = {role} - {'manager'}        # 1C91: the manager's step is the approvers', manager or not
        if approver:
            mine.add('manager')
        if reviewer:
            mine.add('reviewer')
        if not (mine & set(act)) and not creator_acts:
            return 'rules'
    return 'open'


def mark_read(user_id, ids=None, database=None):
    initialize(database)
    with _open(database) as conn:
        if ids:
            ids = [int(i) for i in ids][:200]
            for i in ids:
                conn.execute('UPDATE bm_notifications SET read_at=? WHERE user_id=? AND id=? AND read_at IS NULL', (now(), user_id, i))
        else:
            conn.execute('UPDATE bm_notifications SET read_at=? WHERE user_id=? AND read_at IS NULL', (now(), user_id))
        # 1C43: notices read more than half a year ago are not kept for ever (the approval history stays on the record)
        try:
            cut = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=183)).isoformat()
            conn.execute('DELETE FROM bm_notifications WHERE user_id=? AND read_at IS NOT NULL AND created_at<?', (user_id, cut))
        except Exception:   # noqa: BLE001 — tidying never stops marking as read
            pass
        conn.commit()
    return list_for(user_id, database=database)


# ── 1C63: what a driver sends through a delivery's driver link ────────────────────────────────────────────────────
def delivery_event(ref_id, user_ids, title, body, base_url='', database=None, stage='driver'):
    """Tell the people of a delivery (who made the driver link, who made the delivery) what the driver did: the bell in
    BoilerMech and an e-mail with a button that opens the delivery. Never raises."""
    try:
        initialize(database)
        link = ((base_url or '').rstrip('/') + '/index.html#delivery/' + str(ref_id)) if base_url else ''
        mail = email_delivery.configured()
        with _open(database) as conn:
            _ensure(conn)
            rows = conn.execute('SELECT id,username,display_name,email,role,permissions,active FROM bm_users').fetchall()
            want = {str(x) for x in user_ids if x not in (None, '')}
            people = [r for r in rows if int(r['active'] or 0) == 1 and str(r['id']) in want]
            jobs = []
            for r in people:
                email = (r['email'] or '').strip()
                status = ('queued' if mail else 'off') if email else 'no e-mail'
                cur = conn.execute('INSERT INTO bm_notifications(user_id,kind,ref_id,stage,title,body,actor_name,created_at,email_status) '
                                   'VALUES(?,?,?,?,?,?,?,?,?) RETURNING id', (r['id'], 'delivery', str(ref_id), stage, title[:300], body[:3000], 'Driver', now(), status))
                row = cur.fetchone()
                if mail and email:
                    jobs.append((row[0] if row else None, {'name': r['display_name'] or r['username'], 'email': email}))
            conn.commit()
        if jobs:
            def run():
                for nid, p in jobs:
                    status = 'sent'
                    try:
                        try:
                            designed = email_templates.notice(p['name'], title, body, link, todo='', act=False, button_text='Open the delivery')
                        except Exception:   # noqa: BLE001
                            designed = None
                        email_delivery.send_notice(p['email'], 'BoilerMech · ' + title, f"Hello {p['name']},\n\n{body}\n\n" + (f'Open the delivery: {link}\n\n' if link else '')
                                                   + 'You get this e-mail because you made this delivery or its driver link.', designed, kind='delivery · driver link')
                    except Exception:   # noqa: BLE001 — an e-mail must never break the driver's page
                        status = 'failed'
                    try:
                        with _open(database) as conn:
                            conn.execute('UPDATE bm_notifications SET email_status=? WHERE id=?', (status, nid))
                            conn.commit()
                    except Exception:   # noqa: BLE001
                        pass
            if SYNC or os.environ.get('BM_TEST_SQLITE'):     # the test database (SQLite) takes one writer at a time
                run()
            else:
                threading.Thread(target=run, daemon=True, name='bm-delivery-mail').start()
        return len(people)
    except Exception:   # noqa: BLE001
        return 0


# ── 1D30: a supplier sent its prices through a link, and what became of them ──────────────────────────────────────
def price_event(rec, stage, title, body, actor=None, base_url='', database=None):
    """Tell who asked for the price and who approves: the bell, and an e-mail with a button that opens it. stage 'answered': the
    approvers have something to do; 'approved' / 'rejected' / 'returned': decided (their "to do" is done). Never raises."""
    try:
        initialize(database)
        actor = actor or {}
        ref = str(rec.get('id'))
        link = ((base_url or '').rstrip('/') + '/index.html#open=price:' + ref) if base_url else ''
        mail = email_delivery.configured()
        with _open(database) as conn:
            _ensure(conn)
            rows = [r for r in conn.execute('SELECT id,username,display_name,email,role,permissions,active FROM bm_users').fetchall() if int(r['active'] or 0) == 1]
            told = {str(x[0]) for x in conn.execute("SELECT DISTINCT user_id FROM bm_notifications WHERE kind='price' AND ref_id=?", (ref,)).fetchall()}
            owner = str(rec.get('createdByUserId') or '')
            able = [r for r in rows if _approver(r) and _can_see(r, 'quotedata')] or [r for r in rows if r['role'] == 'admin']
            ids = {str(r['id']) for r in able}
            jobs = []
            for r in rows:
                uid = str(r['id'])
                if uid != owner and not (uid in ids if stage == 'answered' else uid in told):
                    continue
                act = stage == 'answered' and uid in ids
                text = ('To do: Please look at the prices, then approve them or send them back.\n' if act else '') + body
                email = (r['email'] or '').strip()
                mine = uid == str(actor.get('id') or '')            # who pressed the button needs no e-mail about it
                status = ('queued' if mail else 'off') if email and not mine else 'no e-mail'
                cur = conn.execute('INSERT INTO bm_notifications(user_id,kind,ref_id,stage,title,body,actor_name,created_at,email_status) '
                                   'VALUES(?,?,?,?,?,?,?,?,?) RETURNING id', (r['id'], 'price', ref, stage, title[:300], text[:3000], str(actor.get('displayName') or actor.get('username') or 'Supplier')[:120], now(), status))
                row = cur.fetchone()
                if mail and email and not mine:
                    jobs.append((row[0] if row else None, {'name': r['display_name'] or r['username'], 'email': email, 'act': act}))
            conn.commit()
        if jobs:
            def run():
                for nid, p in jobs:
                    status = 'sent'
                    try:
                        try:
                            designed = email_templates.notice(p['name'], title, body, link, todo='Please look at the prices, then approve them or send them back.' if p['act'] else '', act=p['act'], button_text='Open the prices')
                        except Exception:   # noqa: BLE001
                            designed = None
                        email_delivery.send_notice(p['email'], 'BoilerMech · ' + title, f"Hello {p['name']},\n\n{body}\n\n" + (f'Open the prices: {link}\n\n' if link else '')
                                                   + 'You get this e-mail because you asked for this price or approve prices.', designed, kind='price request')
                    except Exception:   # noqa: BLE001 — an e-mail must never break the supplier's page
                        status = 'failed'
                    try:
                        with _open(database) as conn:
                            conn.execute('UPDATE bm_notifications SET email_status=? WHERE id=?', (status, nid))
                            conn.commit()
                    except Exception:   # noqa: BLE001
                        pass
            if SYNC or os.environ.get('BM_TEST_SQLITE'):
                run()
            else:
                threading.Thread(target=run, daemon=True, name='bm-price-mail').start()
        return len(jobs)
    except Exception:   # noqa: BLE001
        return 0


# ── 1C85: a supplier's quotation replaced by a new one ──────────────────────────────────────────────────────────────
def quote_replaced(kind, ref_id, info, actor, base_url='', database=None):
    """Tell the managers and the COO that a quotation was replaced: which record, which supplier, from where to where,
    what it was and what it is now, every rate that went up or down, and why. The bell in BoilerMech and an e-mail with
    a button that opens the record. kind: 'quote' (a Quote record) or 'lorryquote' (a Lorry Quotes rate card).
    Returns [{name, role, email, emailStatus}]. Never raises — the replacement itself is already saved."""
    try:
        import quote_changes
        initialize(database)
        actor = actor or {}
        who = str(actor.get('displayName') or actor.get('username') or 'Someone')[:120]
        label = str(info.get('label') or ('Quote record' if kind == 'quote' else 'Lorry quote'))
        what = 'Quote record' if kind == 'quote' else 'Lorry quote'
        # the subject says which quotation, which supplier, from where to where
        title = ' — '.join(x for x in (f"{what} {label} replaced" if label != what else f"{what} replaced", str(info.get('supplier') or ''), str(info.get('route') or '')) if x)[:240]
        changes = info.get('changes') or []
        summ = quote_changes.summary(changes) if changes else {'text': ''}
        rows = [('Record', label), ('Supplier', info.get('supplier')), ('Route', info.get('route')), ('Replaced by', who),
                ('Why', info.get('reason')), ('Was', info.get('was')), ('Now', info.get('now'))] + ([('Total', info['total'])] if info.get('total') else []) + [('Rates', summ.get('text'))]
        rows += [('', t) for t in quote_changes.lines_text(changes, info.get('currency') or 'RM')]
        body = '\n'.join(f'{k}: {v}' if k else str(v) for k, v in rows if v not in (None, ''))
        base = (base_url or '').rstrip('/')
        link = (f'{base}/index.html#open=quote:{ref_id}' if kind == 'quote' else f'{base}/index.html#lorry/{ref_id}') if base else ''
        mail = email_delivery.configured()
        with _open(database) as conn:
            _ensure(conn)
            people = [r for r in conn.execute('SELECT id,username,display_name,email,role,permissions,active FROM bm_users').fetchall()
                      if int(r['active'] or 0) == 1 and r['id'] != actor.get('id')]
            told = [r for r in people if r['role'] in ('manager', 'coo') and _can_see(r, 'quotation')]
            if not told:                                  # nobody holds the role yet: the administrators hear it instead
                told = [r for r in people if r['role'] == 'admin']
            out, jobs = [], []
            for r in told:
                email = (r['email'] or '').strip()
                status = ('queued' if mail else 'off') if email else 'no e-mail'
                cur = conn.execute('INSERT INTO bm_notifications(user_id,kind,ref_id,stage,title,body,actor_name,created_at,email_status) '
                                   'VALUES(?,?,?,?,?,?,?,?,?) RETURNING id', (r['id'], kind, str(ref_id), 'replaced', title[:300], body[:3000], who, now(), status))
                row = cur.fetchone()
                p = {'name': r['display_name'] or r['username'], 'email': email, 'role': r['role'], 'emailStatus': status}
                out.append(p)
                if mail and email:
                    jobs.append((row[0] if row else None, p))
            conn.commit()
        if jobs:
            def run():
                for nid, p in jobs:
                    status = 'sent'
                    try:
                        try:
                            designed = email_templates.layout(title, f"Hello {p['name']}, {who} replaced {info.get('supplier') or 'a supplier'}'s quotation"
                                                              + (f" for {info.get('route')}" if info.get('route') else '') + ' with a new one.',
                                                              rows=rows, button=('Open the quotation', link) if link else None,
                                                              note='You receive this because you are a manager or the COO: a supplier quotation that jobs take their rates from was replaced. The old rates are kept in its history.',
                                                              eyebrow='Quotation replaced', preheader=f"{label} · {info.get('reason') or ''}")
                        except Exception:   # noqa: BLE001 — the plain text still goes
                            designed = None
                        email_delivery.send_notice(p['email'], 'BoilerMech · ' + title, f"Hello {p['name']},\n\n{body}\n\n" + (f'Open: {link}\n\n' if link else '')
                                                   + 'You get this e-mail because a supplier quotation was replaced in BoilerMech.', designed, kind='quotation replaced')
                    except Exception:   # noqa: BLE001 — an e-mail never undoes the replacement
                        status = 'failed'
                    try:
                        with _open(database) as conn:
                            conn.execute('UPDATE bm_notifications SET email_status=? WHERE id=?', (status, nid))
                            conn.commit()
                    except Exception:   # noqa: BLE001
                        pass
            if SYNC or os.environ.get('BM_TEST_SQLITE'):
                run()
            else:
                threading.Thread(target=run, daemon=True, name='bm-replace-mail').start()
        return out
    except Exception:   # noqa: BLE001
        return []
