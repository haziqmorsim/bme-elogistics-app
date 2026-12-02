"""V1C22: invoice numbers checked by eye against the printed supplier PDF (05112026094938-0001.pdf).

The Excel ledger carried OCR-style mistakes (I read as 1, IN read as /N, a wrong last digit or month).
Every number below was read from the page image itself. apply() corrects one fee record in place and
is used for the shipped ledger, for saved edits in app_state and for records already in the browser.
"""

# wrong reference in the ledger -> (number printed on the invoice, page in the PDF)
FIXES = {
    '129561/N': ('I29561IN', '26'),
    '129853/N': ('I29853IN', '27'),
    '129813/N': ('I29813IN', '28'),
    '1298701/N': ('I29870IN', '29'),
    '129871/N': ('I29871IN', '30'),
    '129816/N': ('I29816IN', '31'),
    'E67519/N': ('E67519IN', '38-39'),
    'ET2607/0704': ('ET2607/0705', '17'),
    'ET2607/D078': ('ET2607/D079', '18'),
    'IVL-2809/125': ('IVL-2609/125', '10-11'),
    'IVL-2609/132': ('IVL-2609/133', '19-20'),
}

# numbers the ledger already had right but flagged as a conflict with an older audit; the page confirms them
CONFIRMED = {
    'IVL-2609/134': '21',   # older audit had IVL-2609/124 (that is S07's number)
    'YID26040084': '43',    # older audit had YTD26040084
}

# invoice number -> (wrong date in the ledger, BILL DATE printed on the invoice)
DATE_FIXES = {
    'E67519IN': ('2026-07-07', '2026-09-07'),
}

SOURCE = '05112026094938-0001.pdf'
REVIEW = 'CHECKED_ON_SUPPLIER_PDF'
TEXT_FIELDS = ('auditNote', 'sourceDateEvidence', 'dateProvenance', 'invoiceAuditNote')


def _swap(text, old, new):
    return text.replace(old, new) if isinstance(text, str) and old in text else text


def _drop_conflict(note):
    if not isinstance(note, str):
        return note
    parts = [p for p in note.split(' | ') if not p.startswith('Invoice reference conflict:')]
    return ' | '.join(parts)


def apply(record):
    """Correct one record in place. Returns True when something changed."""
    if not isinstance(record, dict):
        return False
    changed = False
    old = str(record.get('invoiceRef') or '').strip()
    if old in FIXES:
        new, page = FIXES[old]
        record['invoiceRef'] = new
        record['excelInvoiceRef'] = record.get('excelInvoiceRef') or old
        record['originalInvoiceRef'] = new
        record['invoiceNumberReview'] = REVIEW
        record['auditNote'] = _drop_conflict(record.get('auditNote'))
        for field in TEXT_FIELDS:
            record[field] = _swap(record.get(field), old, new)
        record['invoiceAuditNote'] = (f'Invoice number {new} read from the printed supplier invoice '
                                      f'({SOURCE} p.{page}). The Excel ledger had {old}.')
        anchors = record.get('shipmentAnchors')
        if isinstance(anchors, dict):
            for key, value in list(anchors.items()):
                anchors[key] = _swap(value, old, new)
        changed = True
    ref = str(record.get('invoiceRef') or '').strip()
    if ref == 'IVL-2609/124' and record.get('legacyShipment') == 'S13':
        # the old legacy map gave S13 the S07 number; page 21 prints IVL-2609/134
        record['invoiceRef'] = ref = 'IVL-2609/134'
        record['invoiceNumberReview'] = 'S13_MAP'
        changed = True
    if ref in CONFIRMED and record.get('invoiceNumberReview') not in (None, '', REVIEW):
        before = record.get('originalInvoiceRef')
        record['originalInvoiceRef'] = ref
        record['invoiceNumberReview'] = REVIEW
        record['auditNote'] = _drop_conflict(record.get('auditNote'))
        note = f'Invoice number {ref} read from the printed supplier invoice ({SOURCE} p.{CONFIRMED[ref]}).'
        if before and before != ref:
            note += f' An older audit had {before}.'
        record['invoiceAuditNote'] = note
        changed = True
    if ref in DATE_FIXES:
        wrong, right = DATE_FIXES[ref]
        for field in ('invoiceDate', 'rawDate'):
            if record.get(field) == wrong:
                record[field] = right
                changed = True
        for field in TEXT_FIELDS:
            fixed = _swap(record.get(field), wrong, right)
            if fixed != record.get(field):
                record[field] = fixed
                changed = True
    return changed


def apply_state(state):
    """Correct saved edits and archived records in app_state. Returns how many records changed."""
    count = 0
    if not isinstance(state, dict):
        return 0
    for key in ('overrides', 'archived'):
        box = state.get(key)
        values = box.values() if isinstance(box, dict) else (box if isinstance(box, list) else [])
        for record in values:
            if apply(record):
                count += 1
    return count


def fix_mapping(mapping):
    """Legacy shipment -> invoice number map (invoice_number_mapping.json)."""
    return {k: FIXES.get(v, (v,))[0] for k, v in mapping.items()}
