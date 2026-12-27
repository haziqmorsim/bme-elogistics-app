"""P1 controls: auditable local changes and invoice arithmetic checks.
No network or file storage; caller owns PostgreSQL transaction and access control.
"""
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json

TOLERANCE = Decimal('0.03')

def dec(v):
    if v is None or v == '': return None
    try:
        value = Decimal(str(v).replace(',', ''))
        return value if value.is_finite() else None
    except (ValueError, InvalidOperation): return None

def money(v):
    return str(v.quantize(Decimal('0.01'))) if v is not None else None

def reconcile(req):
    """Assess selected fees against invoice printed totals, without assuming tax rate.
    'blocks' = items that require user correction, not silent override.
    """
    if not isinstance(req, dict): return {'ok': False,'blocks':['Invalid invoice payload'],'warnings':[]}
    doc=req.get('invoice') if isinstance(req.get('invoice'),dict) else {}
    src=doc.get('fees') if isinstance(doc.get('fees'),list) else []
    lines=req.get('lines') if isinstance(req.get('lines'),list) else []
    summary=doc.get('summary') if isinstance(doc.get('summary'),dict) else {}
    blocks=[]; warnings=[]
    if not lines: blocks.append('No approved fee lines selected.')
    for i,r in enumerate(lines,1):
        if not isinstance(r,dict) or r.get('confirmed') is not True:
            blocks.append(f'Fee {i} is not approved.'); continue
        val=dec(r.get('netRM'))
        if val is None or val<0: blocks.append(f'Fee {i}: invalid NET amount.')
    approved_total=sum(((dec(r.get('netRM')) or Decimal(0)) for r in lines if isinstance(r,dict)),Decimal(0))
    extracted_total=sum(((dec(r.get('netRM')) or Decimal(0)) for r in src if isinstance(r,dict)),Decimal(0))
    printed_net=dec(summary.get('netRM'));sst=dec(summary.get('sstRM'));gross=dec(summary.get('grossRM'))
    priced=sum(1 for r in src if isinstance(r,dict) and dec(r.get('netRM')) is not None)
    missing=len(src)-priced
    if missing: blocks.append(f'{missing} detected fee line(s) have no NET amount; review missing charges.')
    if len(lines)<len(src):
        blocks.append(f'Only {len(lines)} of {len(src)} scanned fee line(s) are approved. Remove false positives or approve the outstanding lines before reconciliation.')
    if printed_net is not None:
        if abs(approved_total-printed_net)>TOLERANCE:
            blocks.append(f'Approved fee NET {money(approved_total)} differs from printed invoice NET {money(printed_net)} by {money(approved_total-printed_net)}.')
    else:
        warnings.append('Printed invoice NET not found; manually verify approved total against PDF.')
    if printed_net is not None and gross is not None and sst is not None:
        if abs(printed_net+sst-gross)>TOLERANCE:
            blocks.append(f'Printed NET + SST ({money(printed_net+sst)}) does not reconcile to Gross {money(gross)}.')
    elif gross is not None and printed_net is not None:
        warnings.append('Gross and NET provided but SST is missing; cannot verify tax split.')
    else:
        warnings.append('Insufficient printed NET/SST/Gross values for full invoice arithmetic check.')
    # Candidate duplicates: exact repeated page / line / description / net, and suspicious repeated fee names.
    seen=set(); duplicates=[]
    for i,r in enumerate(lines,1):
        if not isinstance(r,dict):continue
        signature=(str(r.get('page') or 1),str(r.get('lineNumber') or ''),str(r.get('description') or '').strip().casefold(),money(dec(r.get('netRM')) or Decimal(0)))
        if signature in seen:duplicates.append(i)
        seen.add(signature)
    if duplicates:blocks.append('Exact duplicate reviewed fee lines found: '+', '.join(map(str,duplicates))+'.')
    if doc.get('headerConfirmed') is not True:blocks.append('Invoice header not confirmed.')
    return {'ok':not blocks,'status':'READY' if not blocks else 'REVIEW_REQUIRED',
            'approvedCount':len(lines),'detectedCount':len(src),'approvedNet':money(approved_total),
            'detectedNet':money(extracted_total),'printedNet':money(printed_net),'printedSST':money(sst),
            'printedGross':money(gross),'blocks':blocks,'warnings':warnings,
            'note':'No automatic tax-rate assumption. No ACTUAL/QUOTED mixing.'}

# worked out by the page from the service code and the project list, or written by the server: not something a person changed
FEE_STAMPS=('createdBy','createdByUserId','createdAt','updatedBy','updatedByUserId','updatedAt','archivedBy','archivedByUserId','archivedAt')
FEE_DERIVED=('id','stage','service','projectNo','legacyShipment','quotationNumber')   # the job's number is written by the invoice check only

def same_fee(a, b):
    """1D21: a page sends every record back with each save. A record that only lost its stamps, or got its service name filled
    in, was listed as "Edited" by whoever had changed another fee."""
    if a==b:return True
    if not isinstance(a,dict) or not isinstance(b,dict):return False
    text=lambda r:{k:v for k,v in r.items() if k not in FEE_STAMPS and k not in FEE_DERIVED and v not in (None,'',[],{})}
    return text(a)==text(b)

def audit_changes(old, new, at=None, actor=None, was=None):
    """was: what a fee was before its first change, when the saved state had nothing of it (it came from the first ledger or an Excel import)."""
    at=at or datetime.now(timezone.utc).isoformat()
    events=[]
    who=(actor or {}).get('displayName') or (actor or {}).get('username') or 'Unknown'
    who_id=(actor or {}).get('id')
    for kind in ('overrides','archived'):
        before=old.get(kind) if isinstance(old.get(kind),dict) else {}
        after=new.get(kind) if isinstance(new.get(kind),dict) else {}
        for key in sorted(set(before)|set(after)):
            a=before.get(key);b=after.get(key)
            if a is None and kind=='overrides' and str(key) not in (old.get('archived') or {}):a=(was or {}).get(str(key))
            if same_fee(a,b):continue
            events.append({'action':'RECORD_CHANGE','at':at,'recordId':str(key),
               'area':kind,'before':a,'after':b,'reason':'Local user edit (reason not supplied)',
               'actor':who,'actorUserId':who_id,
               'changeType':('DELETE' if b is None else ('CREATE' if a is None else 'EDIT'))})
    # Audit custom classification additions, renames and deletions too.
    old_tax = old.get('taxonomy') if isinstance(old.get('taxonomy'),dict) else {}
    new_tax = new.get('taxonomy') if isinstance(new.get('taxonomy'),dict) else {}
    for section in ('stages','services'):
        prior = old_tax.get(section) if isinstance(old_tax.get(section),dict) else {}
        current = new_tax.get(section) if isinstance(new_tax.get(section),dict) else {}
        for code in sorted(set(prior)|set(current)):
            a, b = prior.get(code), current.get(code)
            if a == b: continue
            action = 'DELETE' if code not in current else ('CREATE' if code not in prior else 'TAXONOMY_CHANGE')
            events.append({'action':action,'at':at,'recordId':'', 'code':code,
                'area':'taxonomy/'+section,'before':a,'after':b,
                'description':f'{section[:-1].title()} {code}',
                'reason':f'{action.title()} {section[:-1]} {code}',
                'actor':who,'actorUserId':who_id,'changeType':action})
    return events

def history_view(state, limit=100):
    """One stream for browser edits, archives, restores and server record changes."""
    rows=[]
    for i,e in enumerate(state.get('history', [])):
        if not isinstance(e,dict):continue
        action=str(e.get('action','')).upper()
        if not action:continue
        rows.append({'historyIndex':i,'at':e.get('at'),'action':action,
           'area':e.get('area',''), 'recordId':str(e.get('recordId') or e.get('id') or e.get('code') or ''),
           'shipment':e.get('shipment',''), 'code':e.get('code',''), 'description':e.get('description',''),
           'reason':e.get('reason',''),
           'actor':e.get('actor','Local operator (not authenticated)'),
           'before':e.get('before'), 'after':e.get('after')})
    return list(reversed(rows[-limit:]))
