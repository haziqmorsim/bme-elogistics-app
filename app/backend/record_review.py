"""1C52 · Review — one step that only says "I looked at it".

Anyone with the Review right (User Management → Review records; COO accounts have it unless an administrator took
it away) can mark a quotation, an invoice review, a work order, a request or a quote record as reviewed. Nothing else
about the record changes. Each reviewer reviews once; several reviewers can each add their review. Everyone who opens
the record, or sees it in a list, sees who reviewed it, as what, and when.

Records reviewed before 1C52 kept one COO review in their own fields (quotation: cooReview; invoice review:
cooReviewedAt / cooReviewedBy) — `reviews_of` shows those too, and `add` keeps them filled for older screens.
"""
import datetime

import access_control
import audit_actor
import job_numbers

ROLE_NAME = {'user': 'User', 'manager': 'Manager', 'coo': 'COO', 'admin': 'Administrator'}
NO_RIGHT = 'You do not have the Review right — an administrator can give it in User Management (Review records).'


class AlreadyReviewed(ValueError):
    pass


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def reviews_of(rec):
    """Every review of a record, oldest first: [{by, role, at, note, userId}] (older single COO reviews included)."""
    rec = rec if isinstance(rec, dict) else {}
    out = [dict(r) for r in rec.get('reviews') or [] if isinstance(r, dict) and r.get('at')]
    legacy = rec.get('cooReview') if isinstance(rec.get('cooReview'), dict) else None
    if legacy and legacy.get('at') and not any(r.get('at') == legacy.get('at') for r in out):
        out.insert(0, {'by': legacy.get('by') or 'COO', 'role': 'COO', 'at': legacy['at'], 'note': legacy.get('note') or ''})
    if rec.get('cooReviewedAt') and not any(r.get('at') == rec.get('cooReviewedAt') for r in out):
        out.insert(0, {'by': rec.get('cooReviewedBy') or 'COO', 'role': 'COO', 'at': rec['cooReviewedAt'], 'note': ''})
    return sorted(out, key=lambda r: str(r.get('at')))


def summary(rec):
    """What a list needs: [{by, role, at}]."""
    return [{'by': r.get('by'), 'role': r.get('role'), 'at': r.get('at')} for r in reviews_of(rec)]


def add(rec, actor, note='', stage=''):
    """Adds the actor's review to rec (a dict that is saved by the caller). Raises PermissionError without the right,
    AlreadyReviewed when this person already reviewed it. Returns the new entry."""
    if not access_control.can_review(actor):
        raise PermissionError(NO_RIGHT)
    uid = (actor or {}).get('id')
    name = audit_actor.actor_name(actor)
    for r in reviews_of(rec):
        if (uid is not None and r.get('userId') == uid) or (uid is None and r.get('by') == name):
            raise AlreadyReviewed('You already reviewed it' + (' on ' + job_numbers.day_text(r.get('at')) if r.get('at') else ''))
    entry = {'by': name, 'userId': uid, 'role': ROLE_NAME.get((actor or {}).get('role'), (actor or {}).get('role') or ''),
             'at': now(), 'note': str(note or '').strip()[:500], 'stage': str(stage or '')[:40]}
    rec['reviews'] = [r for r in (rec.get('reviews') or []) if isinstance(r, dict)] + [entry]
    return entry


def label(entry):
    """'Example Name (COO)' — how a review is named in messages."""
    role = entry.get('role') or ''
    return f"{entry.get('by') or 'Someone'}{' (' + role + ')' if role else ''}"
