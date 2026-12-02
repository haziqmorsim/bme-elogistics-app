"""Position-locked Unimaju NET/TAX/GROSS review suggestions.

Never populates financial ledger fields. All output is REVIEW evidence from
independently OCR'd printed cells; arithmetic checks are necessary, not sufficient.
"""
from decimal import Decimal, ROUND_HALF_UP
import re

_DEC = Decimal('.01')

def _money_candidates(value):
    s=str(value or '').strip().replace(' ','')
    if not s or not re.search(r'\d',s):return set()
    # OCR punctuation is not authoritative; retain only unambiguous formats.
    opts={s}
    if re.fullmatch(r'\d{1,3}(?:,\d{3})*\.\d{2}',s):pass
    elif re.fullmatch(r'\d+[,.]\d{2}',s):opts.add(s.replace(',','.'))
    elif re.fullmatch(r'\d{1,3}(?:,\d{3})+[,\.]\d{2}',s):opts.add(s[:-3].replace(',','').replace('.','')+'.'+s[-2:])
    out=set()
    for o in opts:
        if not re.fullmatch(r'(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}',o):continue
        try:
            n=Decimal(o.replace(',',''))
            if Decimal(0)<=n<=Decimal('100000000'):out.add(n)
        except:pass
    return out

def _read_column(page,x0,x1,top,bottom,psm=6):
    import fitz,pytesseract
    from PIL import Image,ImageEnhance,ImageOps
    from pytesseract import Output
    z=4
    rect=fitz.Rect(page.rect.width*x0,top,page.rect.width*x1,bottom)
    pix=page.get_pixmap(matrix=fitz.Matrix(z,z),clip=rect,alpha=False)
    im=ImageEnhance.Contrast(ImageOps.grayscale(Image.frombytes('RGB',(pix.width,pix.height),pix.samples))).enhance(1.7)
    d=pytesseract.image_to_data(im,config=f'--psm {psm} -c tessedit_char_whitelist=0123456789,.',output_type=Output.DICT,timeout=22)
    out=[]
    for i,s in enumerate(d['text']):
        if not str(s).strip():continue
        yy=top+(d['top'][i]+d['height'][i]/2)/z
        vals=_money_candidates(s)
        if vals:out.append((yy,vals,s))
    return out

def _cells(rows,y,tolerance=3.5):
    vals=[]
    for yy,poss,raw in rows:
        if abs(yy-y)<=tolerance:vals.append((yy,poss,raw))
    # overlapping / duplicate OCR tokens in one column must not be combined
    if len(vals)!=1:return set()
    return vals[0][1]

def propose(page,parsed):
    """Review-only NET suggestions for the 21-row, exact-layout Unimaju table."""
    if str(parsed.get('supplierShort') or '').upper()!='UNIMAJU':return 0
    fees=parsed.get('fees') or []
    indexed={f.get('lineNumber'):f for f in fees if isinstance(f.get('lineNumber'),int)}
    if len(indexed)!=21 or set(indexed)!=set(range(1,22)):return 0
    if not (580<page.rect.width<610 and 820<page.rect.height<860):return 0
    top,bottom=page.rect.height*.399,page.rect.height*.790
    try:
        # Independent readings of printed columns. Do not infer NET from GROSS.
        nrows=_read_column(page,.575,.650,top,bottom)
        grows=_read_column(page,.745,.815,top,bottom)
        trows=_read_column(page,.694,.750,top,bottom)
    except Exception as exc:
        parsed.setdefault('ocrWarnings',[]).append('Additional column reconciliation unavailable: '+type(exc).__name__)
        return 0
    # NET anchors are the authoritative row alignment. 21 source rows must
    # produce exactly 21 monetary cells; otherwise decline ordinal alignment.
    ns=sorted(nrows,key=lambda x:x[0]); anchors=[]
    for yy,values,raw in ns:
        if anchors and yy-anchors[-1]<5:
            # Multiple candidates at same height => ambiguous, decline.
            return 0
        anchors.append(yy)
    if len(anchors)!=21:
        parsed.setdefault('ocrWarnings',[]).append(f'NET column has {len(anchors)} distinct monetary anchors for 21 printed rows; cross-column review skipped')
        return 0
    if not (7<max(anchors[i+1]-anchors[i] for i in range(20))<75):return 0
    accepted=0
    for idx,y in enumerate(anchors,1):
        fee=indexed[idx]
        if fee.get('netRM') is not None:continue
        nets=_cells(nrows,y)
        gross=_cells(grows,y,4.2)
        tax=_cells(trows,y,4.2)
        if not nets or not gross:continue
        combinations=[]
        for n in nets:
            for g in gross:
                if g<n:continue
                for tr in (Decimal('0'),Decimal('.06'),Decimal('.08')):
                    expect=(n*(1+tr)).quantize(_DEC,rounding=ROUND_HALF_UP)
                    if abs(expect-g)>Decimal('.02'):continue
                    amount=(g-n).quantize(_DEC)
                    # Printed tax cell is required for taxable rows. It is
                    # independently read, not reconstructed from gross.
                    if not tax or not any(abs(v-amount)<=Decimal('.02') for v in tax):continue
                    combinations.append((n,g,amount,tr))
        if len(set(combinations))!=1:continue
        n,g,amount,tr=combinations[0]
        evidence={'net':f'{n:.2f}','sst':f'{amount:.2f}','gross':f'{g:.2f}',
                  'taxRate':str(tr),'page':parsed.get('page'),'lineNumber':idx,
                  'source':'independent NET, TAX and GROSS table-column OCR; row-order alignment',
                  'human_review_required':True,
                  'notice':'NOT VERIFIED: inspect printed fee row, QTY, rate and full invoice before confirmation.'}
        old=fee.get('amountReviewSuggestion')
        # An existing conflicting suggestion is a RED flag, not a tie-break.
        if old and str(old.get('net'))!=evidence['net']:
            fee.setdefault('warnings',[]).append('Conflicting independent NET evidence. No automatic value selected.')
            fee['amountEvidenceConflict']={'prior':old,'column':evidence}
            continue
        fee['amountReviewSuggestion']=evidence
        fee.setdefault('warnings',[]).append('NET/TAX/GROSS column arithmetic matches; HUMAN financial review required')
        accepted+=1
    if accepted:parsed.setdefault('ocrWarnings',[]).append(f'{accepted} NET/TAX/GROSS source-column review suggestions; none auto-approved')
    return accepted
