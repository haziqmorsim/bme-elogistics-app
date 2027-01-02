"""Supplier comparison export in the uploaded PB0942/PB0931/PB0932 single-sheet style.
Only the quotation supplied to this endpoint is used; no template sample prices are copied.
"""
from io import BytesIO
import re
from quotation_board import _parse_quote_rate
from math import isfinite
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.page import PageMargins

INK='263746'; NAVY='243D4D'; TEAL='EDF1F2'; SILVER='FFFFFF'; WHITE='FFFFFF'; TOTAL='FFFFFF'

def txt(v, limit=32000):
    s=str(v if v is not None else '')[:limit]
    return "'"+s if s.lstrip().startswith(('=','+','-','@')) else s

def num(v):
    if v in (None,''):return None
    try:
        n=float(v)
        return n if isfinite(n) else None
    except (TypeError,ValueError):return None

def money(c): c.number_format='#,##0.00;[Red](#,##0.00);–'

def heading(c, bg=NAVY, color=WHITE, size=10):
    # 1C87: printed plain — no coloured bands: dark lettering on white, a line under the heading (a bolder one under the
    # title and the grand totals, which had the dark band)
    c.fill=PatternFill(fill_type=None)
    c.font=Font(name='Arial',size=size,bold=True,color=INK)
    c.alignment=Alignment(horizontal='center',vertical='center',wrap_text=True)
    line=Side(style='medium' if bg==NAVY else 'thin',color=NAVY if bg==NAVY else '9AABB6')
    c.border=Border(left=c.border.left,right=c.border.right,top=c.border.top,bottom=line)

def make_excel(doc):
    if not isinstance(doc,dict):raise ValueError('Invalid quotation document')
    suppliers=doc.get('suppliers') or [];sections=doc.get('sections') or []
    if not isinstance(suppliers,list) or not 2<=len(suppliers)<=6:raise ValueError('Requires 2–6 suppliers')
    if not isinstance(sections,list) or len(sections)>100:raise ValueError('Invalid section count')
    fees=sum(len(sec.get('rows') or []) for sec in sections if isinstance(sec,dict))
    if fees>12000:raise ValueError('Too many fee lines')
    meta=doc.get('meta') or {};n=len(suppliers)
    import quotation_board
    cover={s.get('id'):quotation_board.covers(doc,s.get('id')) for s in suppliers}   # 1C79: what each lump sum covers
    names={str(r.get('id')):txt(str(r.get('name') or '').split('\n')[0],80) for sec in sections if isinstance(sec,dict) for r in sec.get('rows') or [] if isinstance(r,dict)}
    wb=Workbook();ws=wb.active;ws.title='Supplier Comparison'
    # Uploaded reference workbooks use a wide fee-description block, supplier groups
    # of five cost columns separated by one narrow gutter, and shipment details above.
    # These locations follow the common PB0931/PB0932 layout.
    last=4+6*n
    ws.sheet_view.showGridLines=False
    for col in range(1,6):ws.column_dimensions[get_column_letter(col)].width=12 if col>1 else 24
    for i in range(n):
        start=6+6*i
        for off,w in enumerate((16,11,16,13,20,3)):
            ws.column_dimensions[get_column_letter(start+off)].width=w
    ws.column_dimensions['A'].width=27
    ws.merge_cells('A1:E2');ws['A1']='BOILERMECH  |  SUPPLIER COST COMPARISON';heading(ws['A1'],size=14)
    ws.row_dimensions[1].height=27;ws.row_dimensions[2].height=17
    day=lambda v:'/'.join(reversed(str(v)[:10].split('-'))) if re.fullmatch(r'\d{4}-\d{2}-\d{2}',str(v or '')[:10]) else str(v or '').strip()   # 1D21: every date as 31/01/2027
    # 1C84: the customer and the site apart
    local=meta.get('direction')=='Local'   # 1D17: a lorry job — where it picks up and the delivery date in place of the site and the term
    info=[(3,'Project No./PO No.',meta.get('project')),(4,{'Import':'Shipper','Local':'Deliver to'}.get(meta.get('direction'),'Customer'),meta.get('customer')),(5,'Pick up from',meta.get('pickupCompany')) if local else (5,'Site',meta.get('site')),(6,'Origin',meta.get('origin')),(7,'Destination',meta.get('destination')),(8,'Delivery date',day(meta.get('deliveryDate'))) if local else (8,'Term',meta.get('term')),(9,'Requested by',meta.get('requestedBy'))]
    if local:info.append((10,'Term',meta.get('term')))   # 1D24: a Local job has its term and its CBM too, one row more
    header=11 if local else 10
    via=[x for x in meta.get('via') or [] if isinstance(x,dict) and str(x.get('place') or '').strip()] if local and isinstance(meta.get('via'),list) else []
    if via:info.append((11,'Stops on the way','; '.join(('Drop off: ' if x.get('kind')=='drop' else 'Pick up: ')+str(x['place']).strip().replace(';',',') for x in via)));header=12   # 1D55
    for r,k,v in info:
        ws.cell(r,1,k).font=Font(name='Arial',bold=True,size=10,color=INK)
        ws.merge_cells(start_row=r,start_column=2,end_row=r,end_column=5)
        ws.cell(r,1).alignment=Alignment(vertical='center')
        ws.cell(r,2,txt(v));ws.cell(r,2).alignment=Alignment(wrap_text=True,vertical='center');ws.cell(r,2).font=Font(name='Arial',size=10,color=INK)
        ws.row_dimensions[r].height=24
    import job_numbers
    ws.cell(3,6,'Job No.');ws.cell(3,8,txt(job_numbers.display(doc.get('quotationNumber'))))   # 1C75: J-<n>
    ws.cell(4,6,'Date');ws.cell(4,8,txt(day(meta.get('date'))))
    if local:ws.cell(5,6,'Lorry');ws.cell(5,8,txt(meta.get('lorry')))
    r=10 if local else 5
    ws.cell(r,6,'CBM / m³');ws.cell(r,8,num(meta.get('cbm')))
    ws.cell(6,6,'Weight / KG');ws.cell(6,8,num(meta.get('weight')))
    if str(meta.get('trips') or '').strip():ws.cell(8,6,'No. of trips');ws.cell(8,8,num(meta.get('trips')) or txt(meta.get('trips')));ws.cell(8,6).font=Font(name='Arial',size=10,bold=True,color=INK)   # 1C83
    ws.cell(7,6,'Cargo');ws.merge_cells(start_row=7,start_column=8,end_row=7,end_column=min(last,15));ws.cell(7,8,txt(meta.get('cargo')))
    ws.row_dimensions[7].height=32
    # 1D21: how long the prices are valid; the figures of the head read like its words (same letters, same height, to the left)
    a,b=day(meta.get('validFrom')),day(meta.get('validUntil'))
    if a or b:ws.cell(9,6,'Prices valid');ws.cell(9,8,a+' – '+b if a and b else 'until '+b if b else 'from '+a)
    for r in range(3,header):
        ws.cell(r,6).font=Font(name='Arial',size=10,bold=True,color=INK);ws.cell(r,6).alignment=Alignment(vertical='center')
        c=ws.cell(r,8);c.font=Font(name='Arial',size=10,color=INK);c.alignment=Alignment(horizontal='left',vertical='center',wrap_text=r==7)
        if isinstance(c.value,float):c.number_format='#,##0' if c.value==int(c.value) else '#,##0.###'
    ws.merge_cells(start_row=header,start_column=1,end_row=header+1,end_column=5)
    heading(ws.cell(header,1,'FEE DESCRIPTION'),bg=NAVY)
    for i,s in enumerate(suppliers):
        start=6+6*i
        ws.merge_cells(start_row=header,start_column=start,end_row=header,end_column=start+4)
        heading(ws.cell(header,start,txt(s.get('name') or f'Supplier {i+1}')),bg=NAVY,size=11)
        for off,label in enumerate(('Cost per UOM','QTY','UOM','Ex Rate','Total Charges (MYR)')):
            heading(ws.cell(header+1,start+off,label))
    ws.row_dimensions[header].height=27;ws.row_dimensions[header+1].height=32
    row=header+2;gross_ranges=[[] for _ in suppliers]
    for sec in sections:
        if not isinstance(sec,dict):continue
        section_name=txt(sec.get('name') or 'Other Charges')
        ws.merge_cells(start_row=row,start_column=1,end_row=row,end_column=last)
        h=ws.cell(row,1,section_name);heading(h,bg='E8EDEF',color=INK,size=10);h.alignment=Alignment(horizontal='left',vertical='center',indent=1)
        ws.row_dimensions[row].height=24
        row+=1;first=row
        for fee in sec.get('rows') or []:
            if not isinstance(fee,dict):continue
            ws.merge_cells(start_row=row,start_column=1,end_row=row,end_column=5)
            desc=txt(fee.get('name') or fee.get('description') or '')
            # 1C79: a lump sum (inclusive price) says what it covers, supplier by supplier
            for s in suppliers:
                inc=cover.get(s.get('id'),{}).get(str(fee.get('id')),[])
                if inc:desc+='\n'+(txt(s.get('name'),60)+' includes: ' if n>1 else 'Includes: ')+', '.join(inc)
            dc=ws.cell(row,1,desc);dc.alignment=Alignment(wrap_text=True,vertical='top')
            dc.font=Font(name='Arial',size=10,color=INK)
            ws.row_dimensions[row].height=min(140,max(28,15*(1+len(desc)//72+desc.count('\n'))))
            # Keep body rows unfilled for a calm, print-friendly worksheet.
            for i,s in enumerate(suppliers):
                start=6+6*i; bid=(fee.get('bids') or {}).get(s.get('id'),{}) or {}
                try:
                    rate,currency=_parse_quote_rate(bid.get('rate'))
                except (ValueError,TypeError):
                    rate,currency=None,'MYR'
                qty=num(bid.get('qty'));fx=num(bid.get('fx'))
                if currency!='MYR' and (fx is None or fx<=1):rate=None
                # 1D21: an answer in words ("TBA", "at cost") is written too — the cell was left empty
                vals=(rate if currency=='MYR' and rate is not None else txt(bid.get('rate')) or None,qty,txt(bid.get('uom')),fx if fx and fx>0 else 1)
                if bid.get('notApplicable') and str(bid.get('includedIn') or '') in names:   # 1C79: covered by another price
                    vals=('Incl. in '+names[str(bid.get('includedIn'))],None,'',None)
                for offset,v in enumerate(vals):
                    c=ws.cell(row,start+offset,v)
                    c.alignment=Alignment(vertical='top',horizontal='center' if offset>0 else 'right',wrap_text=True)
                    # All fee data cells have plain white fill and dark text, including UOM.
                    c.fill=PatternFill('solid',fgColor=WHITE)
                    c.font=Font(name='Arial',size=10,color=INK)
                    if offset in (0,3) and v is not None:money(c)   # 1D21: a QTY is a count (4), not money (4.00)
                total=ws.cell(row,start+4)
                if rate is not None and rate>=0 and qty is not None and qty>0 and bid.get('uom') and not bid.get('notApplicable'):
                    a,b,d=[get_column_letter(start+k) for k in (0,1,3)]
                    if currency=='MYR':total.value=f'={a}{row}*{b}{row}*{d}{row}'
                    else:total.value=round(rate*qty*float(fx),2) # foreign rate stays visible as original text; converted total is numeric
                total.fill=PatternFill('solid',fgColor=WHITE);total.font=Font(name='Arial',bold=True,color=INK,size=10)
                total.alignment=Alignment(horizontal='right',vertical='top');money(total)
            row+=1
        ws.merge_cells(start_row=row,start_column=1,end_row=row,end_column=5)
        heading(ws.cell(row,1,section_name+'  •  Subtotal'),bg='E8EDEF',color=INK)
        for i in range(n):
            col=10+6*i;letter=get_column_letter(col)
            c=ws.cell(row,col,f'=SUM({letter}{first}:{letter}{row-1})' if first<row else 0)
            heading(c,bg='E8EDEF',color=INK);money(c);c.alignment=Alignment(horizontal='right',vertical='center')
        ws.row_dimensions[row].height=27;row+=1
    # Reconcile each supplier from its section subtotals, preserving individual blank fees.
    rows_totals=[]
    for label in ('SUBTOTAL (MYR)','DISCOUNT (MYR)','NET (MYR)','SST BASE (MYR)','SST (%)','SST AMOUNT (MYR)','GRAND TOTAL (MYR)'):
        ws.merge_cells(start_row=row,start_column=1,end_row=row,end_column=5)
        heading(ws.cell(row,1,label),bg=NAVY if 'GRAND' in label else 'DCEDEB',color=WHITE if 'GRAND' in label else INK)
        rows_totals.append(row);row+=1
    subtotal_r,discount_r,net_r,base_r,pct_r,sst_r,grand_r=rows_totals
    for i,s in enumerate(suppliers):
        col=10+6*i;letter=get_column_letter(col)
        subtotal_cells=[]
        for r in range(12,subtotal_r):
            cc=ws.cell(r,col)
            if isinstance(cc.value,str) and cc.value.startswith('=SUM('):subtotal_cells.append(f'{letter}{r}')
        ws.cell(subtotal_r,col,'='+ '+'.join(subtotal_cells) if subtotal_cells else 0)
        ws.cell(discount_r,col,max(0,num(s.get('discount')) or 0))
        ws.cell(net_r,col,f'=MAX(0,{letter}{subtotal_r}-{letter}{discount_r})')
        base=num(s.get('sstCalcBase'));pct=num(s.get('sstPercent'))
        # Exact displayed SST entered by the user overrides percentage calculation.
        entered=num(s.get('sstAmount'))
        # 1D82: an SST that came as an amount ("SST RM 301.60") stood under "base 8,870.00, 0 %": no base and no per cent are made up for it
        said=bool(entered) and abs((base or 0)*(pct or 0)/100-entered)>.011
        ws.cell(base_r,col,base if base is not None else None if said else f'={letter}{net_r}')
        ws.cell(pct_r,col,pct if pct and (not said or base is not None) else 'as quoted' if said else pct if pct is not None else (num(s.get('tax')) or 0))
        ws.cell(sst_r,col,entered if entered is not None else f'={letter}{base_r}*{letter}{pct_r}/100')
        ws.cell(grand_r,col,f'={letter}{net_r}+{letter}{sst_r}')
        for r in rows_totals:
            c=ws.cell(r,col);heading(c,bg=NAVY if r==grand_r else 'DCEDEB',color=WHITE if r==grand_r else INK)
            c.alignment=Alignment(horizontal='right',vertical='center');money(c)
    # 1C83: fumigation & insurance — quoted by other suppliers, not in the comparison — listed under the totals and
    # added to every supplier's total: the grand total incl. fumigation & insurance
    services=[x for x in (doc.get('services') or []) if isinstance(x,dict)][:20]
    end_r=grand_r
    if services:
        row=grand_r+1
        def svc_amount(x):
            try:v,cur=_parse_quote_rate(x.get('rate'))
            except ValueError:return None
            q=num(str(x.get('qty') if str(x.get('qty') or '').strip() else '1').replace(',',''))
            return round(v*q,2) if cur=='MYR' and v>=0 and q is not None and q>0 else None
        # 1C85: two suppliers quoting the same service — one is counted (the one chosen, else the lowest supplier)
        sk=lambda x:str(x.get('supplier') or '').strip().upper()
        from workorders import svc_kind   # 1D16: one rule for what is the same service
        def counted(x):
            same=[y for y in services if svc_kind(y)==svc_kind(x)]
            sups=list(dict.fromkeys(sk(y) for y in same))
            if len(sups)<2:return True
            pick=next((y for y in same if y.get('pick')),None)
            if pick:return sk(x)==sk(pick)
            tot=lambda n:sum((svc_amount(y) if svc_amount(y) is not None else float('inf')) for y in same if sk(y)==n)
            return sk(x)==min(sups,key=tot)
        svc_r=row;tot_r=row+1
        # 1C89: a haulier's lorry beside the comparison ("Lorry transport") is said so — fumigation & insurance as before
        kinds={str(x.get('kind') or 'Other service') for x in services}
        lorry=('Lorry transport' in kinds);fi=any(k!='Lorry transport' for k in kinds)
        what='LORRY TRANSPORT AND OTHER SERVICES' if lorry and fi else 'LORRY TRANSPORT' if lorry else 'OTHER SERVICES'   # 1D64 (asked)
        for r,label in ((svc_r,what+' (MYR) · OTHER SUPPLIERS'),(tot_r,'GRAND TOTAL INCL. '+what+' (MYR)')):
            ws.merge_cells(start_row=r,start_column=1,end_row=r,end_column=5)
            heading(ws.cell(r,1,label),bg=NAVY if r==tot_r else 'FFF4DE',color=WHITE if r==tot_r else INK)
        list_r=tot_r+2;svc_from=list_r
        ws.merge_cells(start_row=list_r,start_column=1,end_row=list_r,end_column=5)
        heading(ws.cell(list_r,1,what+' — OTHER SUPPLIERS, NOT IN THE COMPARISON'),bg='FFF4DE',color=INK)
        ws.merge_cells(start_row=list_r,start_column=6,end_row=list_r,end_column=7)
        for col,label in ((6,'SUPPLIER'),(8,'RATE'),(9,'QTY / UOM'),(10,'TOTAL (MYR)')):heading(ws.cell(list_r,col,label),bg='FFF4DE',color=INK)
        ws.row_dimensions[list_r].height=27
        first=list_r+1
        for k,x in enumerate(services):
            r=first+k;a=svc_amount(x)
            ws.merge_cells(start_row=r,start_column=1,end_row=r,end_column=5)
            ws.cell(r,1,txt(' · '.join(dict.fromkeys(v for v in (str(x.get('kind') or '').strip(),str(x.get('name') or '').strip()) if v)),300)).alignment=Alignment(wrap_text=True,vertical='top')
            ws.merge_cells(start_row=r,start_column=6,end_row=r,end_column=7)
            ws.cell(r,6,txt((x.get('supplier') or '—')+('' if counted(x) else ' (not counted)'),120))
            try:rv,rc=_parse_quote_rate(x.get('rate'))
            except ValueError:rv,rc=None,''
            rc_=ws.cell(r,8,rv if rv is not None and rc=='MYR' and re.fullmatch(r'\d+(?:,\d{3})*(?:\.\d+)?',str(x.get('rate')).strip()) else txt(x.get('rate') or '',40))
            rc_.alignment=Alignment(horizontal='right')
            if isinstance(rc_.value,float):money(rc_)
            ws.cell(r,9,txt(' '.join(v for v in (str(x.get('qty') or '1'),str(x.get('uom') or '')) if v.strip()),40))
            c=ws.cell(r,10,a if a is not None else None);money(c);c.font=Font(name='Arial',bold=True,color=INK,size=10)
        used=[f'J{first+k}' for k,x in enumerate(services) if counted(x)]
        svc_sum='='+'+'.join(used) if used else 0
        for i in range(n):
            col=10+6*i;letter=get_column_letter(col)
            ws.cell(svc_r,col,svc_sum);ws.cell(tot_r,col,f'={letter}{grand_r}+{letter}{svc_r}')
            for r in (svc_r,tot_r):
                c=ws.cell(r,col);heading(c,bg=NAVY if r==tot_r else 'FFF4DE',color=WHITE if r==tot_r else INK)
                c.alignment=Alignment(horizontal='right',vertical='center');money(c)
        end_r=first+len(services)-1
    ws.freeze_panes=f'F{header+2}';ws.print_options.horizontalCentered=True
    ws.print_title_rows=f'1:{header+1}';ws.sheet_properties.pageSetUpPr.fitToPage=True
    ws.page_setup.orientation='landscape';ws.page_setup.paperSize=ws.PAPERSIZE_A3
    ws.page_setup.fitToWidth=1;ws.page_setup.fitToHeight=0
    ws.print_area=f'A1:{get_column_letter(last)}{end_r}'
    ws.page_margins=PageMargins(left=.25,right=.25,top=.3,bottom=.35,header=.15,footer=.15)
    # 1C87: the table printed with lines — every cell of the comparison boxed by a thin grey line (the heading lines kept);
    # the narrow gutter between two suppliers and the empty rows between the blocks stay open
    grid=Side(style='thin',color='9AABB6');svc_from=locals().get('svc_from')
    gutters={6+6*i+5 for i in range(n)}
    merged_rows=set()
    for rg in ws.merged_cells.ranges:
        for rr in range(rg.min_row,rg.max_row+1):merged_rows.add(rr)
    for r in range(header,ws.max_row+1):
        if r not in merged_rows and all(ws.cell(r,c).value in (None,'') for c in range(1,last+1)):continue
        for c in range(1,(10 if svc_from and r>=svc_from else last)+1):
            if c in gutters:continue
            cell=ws.cell(r,c);b=cell.border
            cell.border=Border(left=b.left if b.left and b.left.style else grid,right=b.right if b.right and b.right.style else grid,
                               top=b.top if b.top and b.top.style else grid,bottom=b.bottom if b.bottom and b.bottom.style else grid)
    output=BytesIO();wb.save(output)
    import xlsx_brand   # 1C87: the BoilerMech Energy logo beside the title
    return xlsx_brand.add_logo(output.getvalue(),{1:(5,0,52)})
