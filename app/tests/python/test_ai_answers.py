"""Read-only, deterministic regression of grounded AI query responses and OCR safety checks."""
import json, math
from pathlib import Path
import assistant_engine as ai
from logistics_semantics import fee_family, equipment
from unimaju_amount_proof import verify_columns
root=Path(__file__).resolve().parent.parent.parent
rows=json.loads((root/'data/Audited_Fee_Data.json').read_text(encoding='utf8'))
projects=sorted({r['shipment'] for r in rows if r.get('shipment')})
issues=[];checks=0
for project in projects[:35]:
    # Four independent query variants per real source project.
    for question in [f'How many fees for {project}?',f'Show actual fees for {project}',f'Compare quoted and actual for {project}',f'What is the total cost for {project}?']:
        try:
            response=ai.answer(question,rows)
            assert isinstance(response.get('recordCount'),int) and response['recordCount']>=0
            assert response['recordCount']<=len(rows)
            assert response['queryEngineVersion']
            assert 'nan' not in str(response.get('actual',{})).lower()
        except Exception as exc:issues.append({'question':question,'error':str(exc)[:250]})
        checks+=1
for question in ['Show THC fee','Show B/L fee','How much actual','How many 40T fees?','How many 40FT fees?','All invoice evidence','Find unknown pink balloon fees','What is total NET?','Show missing NET','Compare suppliers']:
    try:
        x=ai.answer(question,rows)
        assert 0<=x['recordCount']<=len(rows)
    except Exception as exc:issues.append({'question':question,'error':str(exc)[:250]})
    checks+=1
for value in [None,'','nan','NaN','Inf','Infinity','-inf','1e999','100','100.25']:
    v=ai.val(value)
    try:
        assert v is None or math.isfinite(v)
        assert 'nan' not in ai.money(value).lower()
        assert 'inf' not in ai.money(value).lower()
    except Exception as exc:issues.append({'value':repr(value),'error':str(exc)})
    checks+=1
for a,b,should in [('B/L Fee','Bill of Lading Fee',True),('THC','Terminal Handling Charges',True),('B/L Fee','THC',False),('Haulage 40T','Haulage 40FT',False)]:
    try:
        compatible = fee_family(a)==fee_family(b) and (equipment(a)==equipment(b) or not (equipment(a)["tonnage"] or equipment(a)["lengthFt"] or equipment(b)["tonnage"] or equipment(b)["lengthFt"]))
        assert compatible is should,(a,b,compatible)
    except Exception as exc:issues.append({'match':[a,b],'error':str(exc)})
    checks+=1
for a,b,valid in [('100.00','106.00',True),('100.00','108.00',True),('100.00','109.00',False),('nan','100.00',False)]:
    try:assert (verify_columns(a,b) is not None)==valid
    except Exception as exc:issues.append({'columns':[a,b],'error':str(exc)})
    checks+=1
print(json.dumps({'tests':checks,'passed':checks-len(issues),'failed':len(issues),'issues':issues[:20]},indent=2))
