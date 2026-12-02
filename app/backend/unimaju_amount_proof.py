"""Conservative monetary suggestions for the dense Unimaju charge-table layout.

This is not an ML model, nor does it auto-approve anything.  A valid suggestion
requires source-image evidence in separate NET and Gross columns, plus the
printed rate and quantity when available. Reviewers must inspect the original.
"""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re

MONEY = re.compile(r"^(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}$")

def money(raw):
    s = str(raw or '').strip().replace(' ', '')
    if not MONEY.fullmatch(s):
        return None
    try:
        val = Decimal(s.replace(',', ''))
        return val if val >= 0 else None
    except InvalidOperation:
        return None

def verify_columns(net, gross, rate=None, quantity=None, tax_rate=None):
    """Never infer NET from gross. The NET cell MUST have its own OCR evidence."""
    n,g=money(net),money(gross)
    if n is None or g is None: return None
    if tax_rate is None:
        rates=(Decimal('0'),Decimal('0.06'),Decimal('0.08'))
    else:
        rates=(Decimal(str(tax_rate)),)
    valid_tax=any(abs((n*(1+r)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)-g)<=Decimal('.02') for r in rates)
    if not valid_tax: return None
    if rate is not None and quantity is not None:
        p=money(rate)
        try:q=Decimal(str(quantity))
        except InvalidOperation:return None
        if p is None or q<=0 or abs(p*q-n)>Decimal('.02'):return None
    return {'net':str(n),'gross':str(g),'source':'separate NET and Gross printed cells','human_review_required':True}

def _words(page, x0, x1, y0=.37, y1=.82, zoom=3):
    import fitz, pytesseract
    from PIL import Image, ImageOps
    from pytesseract import Output
    r=page.rect
    rect=fitz.Rect(r.width*x0,r.height*y0,r.width*x1,r.height*y1)
    pix=page.get_pixmap(matrix=fitz.Matrix(zoom,zoom),clip=rect,alpha=False)
    im=ImageOps.grayscale(Image.frombytes('RGB',(pix.width,pix.height),pix.samples))
    data=pytesseract.image_to_data(im,config='--psm 6',output_type=Output.DICT,timeout=18)
    out=[]
    for i,token in enumerate(data['text']):
        t=token.strip()
        if t:
            out.append((r.height*y0+(data['top'][i]+data['height'][i]/2)/zoom,t))
    return out

def propose(page, parsed):
    """Add REVIEW-only amounts to line objects, never netRM and never confirmed.

    Restricted to the printed 21-line Unimaju layout. If the original page or
    column alignment differs, the function safely declines to give suggestions.
    """
    if str(parsed.get('supplierShort','')).upper()!='UNIMAJU':return 0
    fees=parsed.get('fees') or []
    indices={f.get('lineNumber'):f for f in fees if isinstance(f.get('lineNumber'),int)}
    if not all(n in indices for n in range(1,22)):return 0
    try:
        net=[(y,money(t)) for y,t in _words(page,.581,.645) if money(t) is not None]
        gross=[(y,money(t)) for y,t in _words(page,.752,.808) if money(t) is not None]
        rates=[(y,money(t)) for y,t in _words(page,.462,.524) if money(t) is not None]
    except Exception as e:
        parsed.setdefault('ocrWarnings',[]).append('Independent monetary column review unavailable: '+type(e).__name__)
        return 0
    # Different source rows can have a long multi-line description. Build
    # source-page vertical anchors from the UNION of amount columns, then OCR
    # the printed row number for each. Never assign row N solely from the Nth
    # monetary cell; a missed OCR value would shift all following fees.
    def group(rows):
        groups=[]
        for y,v in sorted(rows):
            if groups and abs(y-groups[-1][0])<4:
                continue # duplicate-looking OCR cell is ambiguous, decline later
            groups.append((y,v))
        return groups
    nrows=group(net);grows=group(gross);rrows=group(rates)
    ys=[]
    for y,_ in sorted(nrows+grows+rrows):
        if not ys or y-ys[-1]>4.1:
            ys.append(y)
    if not 15<=len(ys)<=25:
        parsed.setdefault('ocrWarnings',[]).append('Printed table row coordinates ambiguous; no monetary evidence proposed')
        return 0
    # Strict template guard: fill a missing monetary anchor ONLY if a printed
    # row number in the left margin identifies its location. The resulting
    # 21 positions must agree with many independently OCR'd printed row IDs.
    import pytesseract, fitz
    from PIL import Image, ImageOps, ImageEnhance
    from pytesseract import Output
    # Read the row-number COLUMN ONCE, not 21 separate Tesseract processes.
    # A missing or suspicious ID simply disqualifies the corresponding amount.
    top, bottom = min(ys)-8, max(ys)+8
    r=fitz.Rect(page.rect.width*.146,top,page.rect.width*.190,bottom)
    pix=page.get_pixmap(matrix=fitz.Matrix(4,4),clip=r,alpha=False)
    im=ImageEnhance.Contrast(ImageOps.grayscale(Image.frombytes('RGB',(pix.width,pix.height),pix.samples))).enhance(1.8)
    try:
        data=pytesseract.image_to_data(im,config='--psm 6 -c tessedit_char_whitelist=0123456789',output_type=Output.DICT,timeout=12)
        ids=[]
        for i,t in enumerate(data.get('text',[])):
            t=str(t).strip()
            if re.fullmatch(r'\d{1,2}',t) and 1<=int(t)<=21:
                yy=top+(data['top'][i]+data['height'][i]/2)/4
                ids.append((yy,int(t)))
    except (RuntimeError, OSError):
        ids=[]
    def printed_id(y):
        near=[(abs(y-yy),n) for yy,n in ids if abs(y-yy)<=4.8]
        near.sort()
        if not near or (len(near)>1 and abs(near[0][0]-near[1][0])<1.5):
            return None
        return near[0][1]
    # Do not infer prices from row index when there are multiple missing cells.
    if len(ys)==20:
        extra=[]
        for a,b in zip(ys,ys[1:]):
            if b-a<15 or b-a>30:continue
            midpoint=(a+b)/2
            n=printed_id(midpoint)
            if n is not None:
                extra.append((midpoint,n))
        # One unambiguous row-number candidate is required.
        if len(extra)==1:
            ys.append(extra[0][0]);ys.sort()
    if len(ys)!=21:
        parsed.setdefault('ocrWarnings',[]).append(f'Only {len(ys)} amount-row anchors found; skipping ordinal alignment')
        return 0
    labels=[printed_id(y) for y in ys]
    agreeing=sum(label==idx for idx,label in enumerate(labels,1))
    if agreeing<12:
        parsed.setdefault('ocrWarnings',[]).append(f'Only {agreeing}/21 printed row IDs corroborate the amount alignment; no suggestions')
        return 0
    # Any OCR number conflicting with the row order is excluded. Others get
    # no value if NET or Gross is absent/ambiguous, or arithmetic disagrees.
    added=0
    for idx,y in enumerate(ys,1):
        if labels[idx-1] is not None and labels[idx-1]!=idx:continue
        ns=[n for ny,n in nrows if abs(ny-y)<=3.8]
        gs=[g for gy,g in grows if abs(gy-y)<=3.8]
        if len(ns)!=1 or len(gs)!=1:continue
        evidence=verify_columns(str(ns[0]),str(gs[0]),tax_rate=0 if idx==1 else None)
        if evidence is None:continue
        fee=indices[idx]
        if fee.get('netRM') is not None:continue
        fee['amountReviewSuggestion']={**evidence,'page':parsed.get('page'),'lineNumber':idx,
            'notice':'NOT FINANCIALLY VERIFIED. Review original printed QTY, NET, SST and Gross before entry.'}
        fee.setdefault('warnings',[]).append('Separate NET/Gross OCR cells and 21-row layout agree; REVIEW suggestion only')
        added+=1
    if added:
        parsed.setdefault('ocrWarnings',[]).append(f'{added} independent monetary review suggestions; none copied into NET automatically')
    return added
