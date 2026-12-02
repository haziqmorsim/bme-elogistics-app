"""Conservative row-coverage OCR for dense Unimaju charge tables.

The spatial pass only ADDs missing fee candidates. It never supplies NET,
tax, a verified quotation match or approval. Monetary correctness needs an
independent source-level reconciliation.
"""
import re


def rescue_rows(page, parsed):
    if str(parsed.get('supplierShort') or '').upper() != 'UNIMAJU':
        return 0
    # The layout must visibly contain a charge table. Do not use the
    # method on arbitrary Unimaju cover pages or free-text documents.
    import fitz
    import pytesseract
    from pytesseract import Output
    from PIL import Image, ImageOps
    from invoice_scanner import _raster_guarded, suggest_code
    width, height = page.rect.width, page.rect.height
    if not (550 <= width <= 650 and 780 <= height <= 950):
        return 0
    head_rect = fitz.Rect(width*.15, height*.375, width*.87, height*.425)
    pix = _raster_guarded(page, 2.5, clip=head_rect, max_pixels=1500000)
    head = Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
    header = pytesseract.image_to_string(head,config='--psm 6',timeout=8).upper()
    if not ('AMOUNT' in header and ('DESCR' in header or 'PRICE' in header)):
        return 0
    # Positions refer to proportional columns of THIS known document layout,
    # not exact invoice values, customer IDs, dates or monetary amounts.
    y0,y1 = height*.405,height*.785
    money_rect = fitz.Rect(width*.577,y0,width*.676,y1)
    px = _raster_guarded(page, 4.0, clip=money_rect, max_pixels=4000000)
    im=ImageOps.grayscale(Image.frombytes('RGB',(px.width,px.height),px.samples))
    data=pytesseract.image_to_data(im,config='--psm 6',output_type=Output.DICT,timeout=15)
    anchors=[]
    for i,word in enumerate(data['text']):
        word=word.strip()
        if not re.search(r'\d',word):continue
        if not (re.search(r'\d[.,]\d{2}',word) or re.search(r'^\d{2,3}$',word)):continue
        yy=y0+data['top'][i]/4.0
        if not anchors or yy-anchors[-1]>5.1:
            anchors.append(yy)
    # Avoid accidental expansion from table artifacts.
    if not 10<=len(anchors)<=35:return 0
    label_rect=fitz.Rect(width*.116,y0,width*.346,y1)
    px=_raster_guarded(page,4.0,clip=label_rect,max_pixels=6000000)
    desc_im=ImageOps.grayscale(Image.frombytes('RGB',(px.width,px.height),px.samples))
    d=pytesseract.image_to_data(desc_im,config='--psm 6',output_type=Output.DICT,timeout=15)
    words=[]
    for i,w in enumerate(d['text']):
        if w.strip():words.append((y0+d['top'][i]/4.0, d['left'][i], w.strip()))
    existing={int(f.get('lineNumber')) for f in (parsed.get('fees') or []) if isinstance(f.get('lineNumber'),int)}
    added=[]
    for n,y in enumerate(anchors,1):
        if n in existing:continue
        next_y=anchors[n] if n<len(anchors) else y+14
        # First line of a charge is usually just above the monetary line.
        desc_words=[(top,left,w) for top,left,w in words if y-3.0<=top<min(next_y-1,y+15)]
        desc_words.sort(key=lambda v:(round((v[0]-y)/3),v[1]))
        desc=' '.join(w for _,_,w in desc_words).strip()
        desc=re.sub(r'\s+',' ',desc)
        if not re.search(r'[A-Za-z]{3}',desc) or len(desc)<5:
            desc=f'Unresolved numbered charge line {n} (verify source description)'
        code,reason,*_=suggest_code(desc,'')
        added.append({'lineNumber':n,'description':desc[:180],
            'rawText':f'Unimaju spatial table row {n}, approximate source vertical position {y:.1f}pt',
            'page':parsed['page'],'code':code or '', 'stage':code[:2] if code else '',
            'netRM':None,'sstRM':None,'grossRM':None,
            'warnings':['Spatial source-row coverage only. Price, quantity, tax and description NOT financially verified; check original PDF.'],
            'reason':'Spatial OCR row indicator; '+str(reason or ''),
            'confidence':'requires_manual_amount','confirmed':False})
    if added:
        parsed.setdefault('fees',[]).extend(added)
        parsed['fees'].sort(key=lambda r:(int(r.get('lineNumber') or 0),int(r.get('page') or 0)))
        parsed['requiresManualFeeAudit']=True
        parsed.setdefault('ocrWarnings',[]).append(f'Spatial Unimaju row coverage detected {len(anchors)} table rows and restored {len(added)} missing candidates. Values remain unverified.')
    return len(added)
