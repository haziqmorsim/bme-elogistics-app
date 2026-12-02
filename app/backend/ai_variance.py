"""Conservative volume/rate decomposition for like-for-like ACTUAL fee lines.
Does not mistake different route/vendor/equipment/UOM for a supplier rate increase.
"""
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from datetime import datetime

def num(v):
    try:
        x=Decimal(str(v))
        return x if x.is_finite() else None
    except (ValueError,InvalidOperation):return None

def text(v):return str(v or '').strip().casefold()

def month(v):
    s=str(v or '')
    if len(s)>=7 and s[:4].isdigit() and s[4]=='-' and s[5:7].isdigit() and 1<=int(s[5:7])<=12:return s[:7]
    return None

def drivers(records):
    months=defaultdict(list)
    for r in records:
        if r.get('basis')!='ACTUAL' or r.get('_archived') or r.get('excludeOperationalCost') or r.get('statutoryNotOperational'):continue
        m=month(r.get('invoiceDate'));v=num(r.get('netRM'))
        if m and v is not None and v>=0:months[m].append(r)
    periods=sorted(months)
    if len(periods)<2:return {'status':'INSUFFICIENT','note':'At least two months of dated ACTUAL fees are needed.'}
    first,last=periods[0],periods[-1]
    def summarize(rows):
        out=defaultdict(lambda: {'value':Decimal(0),'qty':Decimal(0),'count':0})
        for r in rows:
            key=tuple(text(r.get(k)) for k in ('origin','dest','container','code','description','uom','supplier'))
            q=num(r.get('quantity'));price=num(r.get('netRM'))
            if not all(key) or q is None or q<=0 or price is None:continue
            a=out[key];a['value']+=price;a['qty']+=q;a['count']+=1
        return out
    a=summarize(months[first]);b=summarize(months[last])
    keys=a.keys() & b.keys()
    rate=Decimal(0);volume=Decimal(0);comparable=0;examples=[]
    for key in sorted(keys):
        before=a[key];after=b[key]; p0=before['value']/before['qty'];p1=after['value']/after['qty']
        rate+=(p1-p0)*after['qty']
        volume+=(after['qty']-before['qty'])*p0
        comparable+=1
        if len(examples)<5:
            examples.append({'route':key[0]+' → '+key[1], 'equipment':key[2], 'fee':key[4],
              'supplier':key[6], 'uom':key[5], 'oldUnit':float(round(p0,2)), 'newUnit':float(round(p1,2)),
              'oldQty':float(before['qty']), 'newQty':float(after['qty'])})
    sum_a=sum((num(r.get('netRM')) or Decimal(0) for r in months[first]),Decimal(0))
    sum_b=sum((num(r.get('netRM')) or Decimal(0) for r in months[last]),Decimal(0))
    matched_a=sum((a[k]['value'] for k in keys),Decimal(0))
    matched_b=sum((b[k]['value'] for k in keys),Decimal(0))
    unexplained=(sum_b-sum_a)-(rate+volume)
    return {'status':'COMPARABLE_SUBSET' if keys else 'NOT_COMPARABLE','fromMonth':first,'toMonth':last,
       'fromTotalRM':float(round(sum_a,2)),'toTotalRM':float(round(sum_b,2)),
       'deltaRM':float(round(sum_b-sum_a,2)), 'rateEffectRM':float(round(rate,2)),
       'quantityEffectRM':float(round(volume,2)),'unmatchedMixEffectRM':float(round(unexplained,2)),
       'matchedGroups':comparable,'fromMatchedRM':float(round(matched_a,2)),
       'toMatchedRM':float(round(matched_b,2)), 'examples':examples,
       'caution':'Rate and quantity effects apply only to identical route, equipment, fee, UOM and supplier; unmatched mix is NOT solely supplier switching. Invoice date is used, not delivery date.'}
