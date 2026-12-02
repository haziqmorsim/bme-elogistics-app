"""Optional spatial review candidates for densely printed UNIMAJU invoices.

Amounts are proposed ONLY when OCR from separate columns independently agrees:
quantity x rate == amount excl tax and/or gross == calculated net+6% tax.
These remain human-review suggestions, NEVER approved ACTUAL charges.
"""
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

KEYWORD=re.compile(r'FREIGHT|SURCHARGE|TERMINAL|HANDLING|THC|B[./]?L|SMK|TELEX|SEAL|FORWARDING|EDI|DOCUMENT|CUSTOM|DEPOT|VGM|HAULAGE|STUFFING|TRANSPORT|D/O|FEE|CHARGE',re.I)

def _number(t):
    t=str(t or '').strip().replace(' ','')
    t=t.lstrip('0') or '0'
    # accept explicit 2 decimal digits, not a guessed decimal
    if not re.fullmatch(r'\d{1,3}(?:,\d{3})*(?:\.\d{2})|\d{1,9}\.\d{2}',t):return None
    try:return Decimal(t.replace(',',''))
    except InvalidOperation:return None

def _integer(t):
    s=str(t or '').strip()
    return int(s) if re.fullmatch(r'\d{1,3}',s) else None

def _quant(v):return v.quantize(Decimal('.01'),rounding=ROUND_HALF_UP)

def independently_checked_amount(qty,rate,net,gross,tax_rate=6):
    """Require two independent printed amount cells; never choose Gross as NET."""
    q=_integer(qty);r=_number(rate);n=_number(net);g=_number(gross)
    if not q or r is None or n is None or g is None or r<=0 or n<=0 or g<=0:return None
    calc=_quant(r*q)
    if abs(calc-n)>Decimal('.01'):return None
    if abs(_quant(n*(Decimal(100+tax_rate)/100))-g)>Decimal('.02'):return None
    return float(n)

def _near(words,y,x0,x1):
    matches=[w for w in words if x0<=w['x']<=x1 and abs(w['yc']-y)<=12]
    matches.sort(key=lambda item:item['x'])
    return ' '.join(w['t'] for w in matches)

def spatial_candidates(page, page_number):
    """Returns read-only candidate rows using the printed table grid.

    Only run when the calling scanner independently established a UNIMAJU invoice.
    Never assume missing rows, project, unit price or currency values.
    """
    import pytesseract
    from PIL import Image, ImageEnhance, ImageOps
    import pymupdf as fitz
    rect=fitz.Rect(page.rect.width*.13,page.rect.height*.33,page.rect.width*.95,page.rect.height*.91)
    pix=page.get_pixmap(matrix=fitz.Matrix(3,3),clip=rect,alpha=False)
    # Coordinates are relative to the crop. No cross-document reuse.
    image=ImageEnhance.Contrast(ImageOps.grayscale(Image.frombytes('RGB',(pix.width,pix.height),pix.samples))).enhance(1.5)
    data=pytesseract.image_to_data(image,config='--psm 6',output_type=pytesseract.Output.DICT,timeout=18)
    words=[]
    for i,t in enumerate(data['text']):
        t=t.strip()
        if t:words.append({'t':t,'x':int(data['left'][i]),'yc':int(data['top'][i])+int(data['height'][i])/2})
    # Identify heading columns; never use another company's OCR template.
    header=' '.join(w['t'] for w in words if 140<w['yc']<230).upper()
    if not ('AMOUNT' in header and ('TAX' in header or 'CUR' in header)):return []
    width=image.width
    # This template's description occupies left 1/3, quantity about 32%,
    # rate 48%, NET 65%, gross 87%. Positions must be proven by header.
    # OCR left numbering separately to avoid descriptive text polluting row ids.
    left=image.crop((0,230,int(width*.065),image.height))
    idata=pytesseract.image_to_data(left,config='--psm 6 -c tessedit_char_whitelist=0123456789',output_type=pytesseract.Output.DICT,timeout=10)
    anchors=[]
    for i,t in enumerate(idata['text']):
        number=_integer(t)
        if number is not None and 1<=number<=80:
            cy=int(idata['top'][i])+int(idata['height'][i])/2+230
            anchors.append((cy,number))
    anchors.sort()
    latest=0;out=[];used=set()
    for y,n in anchors:
        if n in used or n<latest or n>latest+3:continue
        label=_near(words,y-7,width*.055,width*.255) or _near(words,y,width*.055,width*.255)
        if len(label)<5 or not KEYWORD.search(label):continue
        # The amount remains empty if any column is unclear.
        qty=_near(words,y,width*.255,width*.285)
        rate=_near(words,y,width*.425,width*.485)
        net=_near(words,y,width*.555,width*.625)
        gross=_near(words,y,width*.745,width*.815)
        amount=independently_checked_amount(qty,rate,net,gross)
        out.append({'lineNumber':n,'description':label,'rawText':f'ROW {n} | QTY {qty} | RATE {rate} | NET {net} | GROSS {gross}',
                    'page':page_number,'netRM':amount,'sstRM':None,'grossRM':None,
                    'warnings':['Spatial OCR candidate; independent source-image review required']+([] if amount is not None else ['Amount columns did not independently reconcile; leave NET blank']),
                    'confidence':'review' if amount is not None else 'requires_manual_amount','confirmed':False,
                    'ocrSource':'UNIMAJU spatial crop, numbered row and fixed table columns'})
        latest=n;used.add(n)
    return out
