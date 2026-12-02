"""V157A: import a whole supplier-comparison workbook (one quotation per sheet) from the app.

Step 1  preview(raw, file_name, user)  -> converts every sheet, checks each supplier total
        against the sheet's Excel total, tells which sheets already exist. Nothing is saved.
Step 2  commit(token, sheets, user)    -> creates the selected NEW sheets as quotation drafts
        in one transaction. Existing quotations are never changed.

The same workbook can be uploaded again later (for example after new sheets were added):
sheets that are already in the database are recognised by their stable ID / source key and
skipped.
"""
import re, secrets, threading, time

import lcl2026_convert as conv
import quotation_board as board
import quotation_lcl2026_import as lcl

MAX_BYTES = 12 * 1024 * 1024
TTL = 30 * 60
_PENDING = {}
_LOCK = threading.Lock()


def _clean_name(name):
    base = re.split(r'[\\/]', str(name or ''))[-1].strip()
    base = re.sub(r'[^\w .()&+-]', '_', base)[:120]
    return base if base.lower().endswith(('.xlsx', '.xlsm')) else (base or 'workbook') + '.xlsx'


def _prune():
    now = time.time()
    for k in [k for k, v in _PENDING.items() if v['expires'] < now]:
        _PENDING.pop(k, None)


def preview(raw, file_name, user):
    if not raw or not raw.startswith(b'PK'):
        raise ValueError('Upload an Excel .xlsx workbook')
    if len(raw) > MAX_BYTES:
        raise ValueError('Excel file must be under 12 MB')
    file_name = _clean_name(file_name)
    try:
        data = conv.convert_bytes(raw, file_name)
    except Exception as exc:  # noqa: BLE001
        raise ValueError('This file could not be read as an Excel workbook: ' + (str(exc)[:160] or type(exc).__name__))
    with board._connect() as conn:
        ids, keys = lcl._existing(conn)
    docs = {d['excelSource']['sheet']: d for d in data['documents']}
    sheets = []
    for rep in data['report']:
        name = rep['sheet']
        if 'error' in rep:
            msg = rep['error']
            if 'Cost per UOM' in msg:
                msg = 'Not a supplier comparison sheet (no "Cost per UOM" header) — left out.'
            sheets.append({'sheet': name, 'status': 'error', 'message': msg})
            continue
        d = docs[name]
        totals = [{'supplier': x['supplier'], 'total': x['quotationTotal'], 'excelTotal': x['excelTotal'], 'match': x['match']}
                  for x in rep['reconciliation']]
        item = {'sheet': name, 'project': d['meta'].get('project', ''), 'destination': d['meta'].get('destination', ''),
                'date': d['meta'].get('date', ''), 'fees': rep['fees'], 'suppliers': totals}
        try:
            board.validate(d)
        except ValueError as exc:
            item.update(status='error', message=str(exc))
        else:
            if d['id'] in ids or d['meta']['sourceImportKey'] in keys:
                item.update(status='exists', message='Already in the database — not changed.')
            elif any(t['excelTotal'] is None for t in totals):
                item.update(status='unverified', message='No Excel total found to check against — open and check after import.')
            elif all(t['match'] for t in totals):
                item.update(status='ok', message='Every supplier total matches the Excel total.')
            else:
                diff = '; '.join(f"{t['supplier']} {t['total']:,.2f} vs Excel {t['excelTotal']:,.2f}" for t in totals if not t['match'])
                item.update(status='check', message='Excel total differs (noted in the quotation): ' + diff)
        sheets.append(item)
    token = secrets.token_urlsafe(18)
    with _LOCK:
        _prune()
        _PENDING[token] = {'expires': time.time() + TTL, 'user': (user or {}).get('id'), 'data': data}
    counts = {}
    for s in sheets:
        counts[s['status']] = counts.get(s['status'], 0) + 1
    return {'ok': True, 'token': token, 'file': file_name, 'sheets': sheets, 'counts': counts}


def commit(token, sheet_names, user):
    if not user or not user.get('id'):
        raise PermissionError('Sign in again to import quotations')
    with _LOCK:
        _prune()
        entry = _PENDING.get(str(token or ''))
    if not entry or entry['user'] != user.get('id'):
        raise ValueError('This upload has expired. Choose the Excel file again.')
    wanted = {str(s) for s in (sheet_names or [])}
    if not wanted:
        raise ValueError('Tick at least one sheet to import')
    data = entry['data']
    docs = [d for d in data['documents'] if d['excelSource']['sheet'] in wanted]
    with board._connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        ids, keys = lcl._existing(conn)
        todo = [d for d in docs if d['id'] not in ids and d['meta']['sourceImportKey'] not in keys]
        created = lcl.create_docs(conn, todo, user, data['sourceFile'])
    with _LOCK:
        _PENDING.pop(str(token), None)
    return {'ok': True, 'created': created, 'skipped': len(docs) - len(created), 'file': data['sourceFile']}
