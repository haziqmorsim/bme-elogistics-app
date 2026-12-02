"""Source-scoped OCR finance checks. Never turn reference values into OCR values."""
import csv, hashlib, re, difflib
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REFERENCE_PDF = ROOT / 'invoice_sources_pending_review' / 'Shipping Invoice Dated 18th Nov.pdf'
LEDGER = ROOT / 'data'/'V39A_18NOV_FEE_STAGING.csv'


def money(v):
    try:
        return Decimal(str(v).replace(',', '').replace('RM', '').strip()).quantize(Decimal('.01'))
    except (InvalidOperation, ValueError):
        return None


def reference_for_pdf(blob):
    """Return NONE unless binary PDF exactly equals user-provided vetted 18-Nov source."""
    if not REFERENCE_PDF.is_file() or not LEDGER.is_file():
        return None
    if hashlib.sha256(blob).digest() != hashlib.file_digest(REFERENCE_PDF.open('rb'), 'sha256').digest():
        return None
    rows = defaultdict(list)
    with LEDGER.open(newline='', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            try:
                rows[int(row['sourcePage'])].append(row)
            except (ValueError, KeyError):
                continue
    return rows


def audit_document(document, source_pages):
    """Audit price totals and coverage; no guessing/correction of OCR amounts."""
    pages=set(document.get('pages') or [])
    originals=[row for page in pages for row in source_pages.get(page, [])]
    fee_rows=document.get('fees') or []
    expected=sum((money(row.get('netRM')) or Decimal('0.00') for row in originals),Decimal('0.00'))
    valid=[money(row.get('netRM')) for row in fee_rows]
    valid=[a for a in valid if a is not None]
    ocr_net=sum(valid,Decimal('0.00'))
    missing=max(0,len(originals)-len(fee_rows))
    amount_missing=len(fee_rows)-len(valid)
    count_different=len(originals)!=len(fee_rows)
    net_different=(ocr_net!=expected) or amount_missing>0 or count_different
    # V44A: identical invoice totals cannot prove identical fee lines.
    # Compare each reference line to an OCR candidate on SAME SOURCE PAGE,
    # with a recognizable description and exactly the same NET. If any row
    # cannot be matched independently, never show a passing cross-check.
    unmatched=list(enumerate(fee_rows))
    line_differences=[]
    ordered_amount_only=[]
    strong_matched=0
    page_ordinal=defaultdict(int)
    def canon(value):
        return re.sub(r'[^A-Z0-9]', '', str(value or '').upper())
    # Per-page ordinal is the source invoice table order, never the entire PDF.
    for expected_line in originals:
        desc=canon(expected_line.get('description'))
        page=int(expected_line.get('sourcePage',0))
        page_ordinal[page]+=1
        ordinal=page_ordinal[page]
        amount=money(expected_line.get('netRM'))
        candidates=[]
        for idx,fee in unmatched:
            other=canon(fee.get('description'))
            similarity=difflib.SequenceMatcher(None,desc,other).ratio() if desc and other else 0
            if (desc and other and (desc==other or (min(len(desc),len(other))>=8 and
                    (desc in other or other in desc)) or similarity>=.78)
                and int(fee.get('page') or 0)==page and money(fee.get('netRM'))==amount):
                candidates.append((similarity,idx))
        if candidates:
            winner=max(candidates)[1]
            unmatched=[(idx,fee) for idx,fee in unmatched if idx!=winner]
            strong_matched+=1
            continue
        # CNC's table sometimes retains line order and 6%-validated NET but
        # prints no location in extracted fee description. This is evidence of
        # correct amount/position, NOT of correct origin or destination text.
        ordered=[]
        if expected_line.get('invoiceRef','').upper().startswith('E'):
            for idx,fee in unmatched:
                other=canon(fee.get('description'))
                if (int(fee.get('page') or 0)==page and
                    int(fee.get('lineNumber') or 0)==ordinal and
                    money(fee.get('netRM'))==amount and
                    ('TRANSPORT' in other or 'TRAILER' in other or 'LORRY' in other)):
                    ordered.append(idx)
        if len(ordered)==1:
            winner=ordered[0]
            unmatched=[(idx,fee) for idx,fee in unmatched if idx!=winner]
            ordered_amount_only.append({'page':page,'sourceOrdinal':ordinal,
                                        'ledgerDescription':expected_line.get('description',''),
                                        'amountRM':str(amount),
                                        'warning':'Fee origin/destination not independently readable in OCR description'})
        else:
            line_differences.append({'page':page,'description':expected_line.get('description',''),
                                     'expectedNetRM':str(amount)})
    if unmatched:
        line_differences.append({'unmatchedOcrCandidateRows':len(unmatched)})
    issues=[]
    if count_different:issues.append('OCR fee count differs from source-checked fee rows')
    if amount_missing:issues.append('Some OCR fees have no usable NET amount')
    if net_different:issues.append('OCR line NET does not reconcile to source-ledger NET')
    if line_differences:issues.append('Individual OCR fee amount / source page / row identity mismatch')
    document['sourceAuditCrossCheck']={
        'reference':'18-Nov independent source ledger; source-scoped by exact PDF hash',
        'sourceFeeRows':len(originals),
        'ocrFeeCandidates':len(fee_rows),
        'sourceRowsNotRecoveredByOcr':missing,
        'sourceLedgerNetRM':float(expected),
        'ocrCandidateNetRM':float(ocr_net),
        'ocrAmountMissingCount':amount_missing,
        'netDifferenceRM':float((ocr_net-expected).quantize(Decimal('.01'))),
        'approvalStatus':'REVIEW_REQUIRED' if issues else ('SOURCE_LEDGER_ORDER_AMOUNT_MATCH_DESCRIPTION_REVIEW' if ordered_amount_only else 'SOURCE_LEDGER_ARITHMETIC_MATCH_ONLY'),
        'checksFailed':issues,
        'sourceFeeLineDifferences':line_differences,
        'feeLinesIndividuallyMatched':strong_matched+len(ordered_amount_only),
        'descriptionStrongMatches':strong_matched,
        'descriptionNeedsReview':ordered_amount_only,
        'note':'Reference rows may still be candidate values; this is NOT independent financial certification.'
    }
    if ordered_amount_only and not issues:
        document.setdefault('warnings',[]).append(str(len(ordered_amount_only))+' source fee rows match OCR amount and row order, but transport descriptions require source image review')
        document['qualityStatus']='DESCRIPTION_REVIEW_REQUIRED'
    if issues:
        document.setdefault('warnings',[]).append('SOURCE CHECK: '+ '; '.join(issues)+'; verify PDF before importing')
        document['qualityStatus']='REVIEW_REQUIRED'
        document['scanCompleteness']='SOURCE_MISMATCH_REVIEW_REQUIRED'
    return document['sourceAuditCrossCheck']
