"""Read-only ACTUAL fee source coverage, not a financial-source certification."""
import json, re
from functools import lru_cache
from pathlib import Path

@lru_cache(maxsize=4)
def _bundled(root):
    root=Path(root)
    try:   # 1C46: on a cloud server these two data files are fetched when used
        import cloud_store
        cloud_store.ensure_data(root/'data'/'Audited_Fee_Data.json',root);cloud_store.ensure_data(root/'data'/'bm_company_data.js',root)
    except Exception:pass
    base=json.loads((root/'data'/'Audited_Fee_Data.json').read_text(encoding='utf-8'))
    path=root/'web'/'excel_unified_records.js'
    if not path.is_file():   # 1D67: a new cloud process has not made it yet (the answer was an error until somebody opened the hub)
        import unified_excel
        unified_excel.make_js(root)
    excel_js=path.read_text(encoding='utf-8')
    excel_match=re.search(r'window\.BM_UNIFIED_EXCEL\s*=\s*(\[.*?\]);',excel_js,re.S)
    if not excel_match:raise RuntimeError('Cannot verify Excel source records')
    excel=json.loads(excel_match.group(1))
    data_js=root/'data'/'bm_company_data.js'   # 1C26: the fee snapshot moved out of index.html
    html=data_js.read_text(encoding='utf-8') if data_js.is_file() else ''
    additions_match=re.search(r'window\.BM_OFFLINE_INVOICE_ADDITIONS\s*=\s*(\{.*?\});',html,re.S)
    additions=list(json.loads(additions_match.group(1)).values()) if additions_match else []
    return base,excel,additions

def coverage(root,state):
    base,excel,additions=_bundled(str(root))
    rows={str(r['id']):r for r in base+excel+additions}
    source_sets={'baseline':base,'excel':excel,'bundledInvoices':additions}
    archived=state.get('archived',{})
    overrides=state.get('overrides',{})
    for k in archived: rows.pop(str(k),None)
    for k,v in overrides.items():
        if str(k) not in archived and isinstance(v,dict):rows[str(k)]=v
    actual=[r for r in rows.values() if r.get('basis')=='ACTUAL']
    quoted=[r for r in rows.values() if r.get('basis')=='QUOTED']
    priced=[r for r in actual if isinstance(r.get('netRM'),(int,float)) and not isinstance(r.get('netRM'),bool)]
    eligible=[r for r in priced if not r.get('statutoryNotOperational') and (not r.get('excludeOperationalCost') or r.get('isExcelSource'))]
    return {'verifiedState':True,'database':'PostgreSQL','sourceCounts':{key:{'total':len(val),'actual':sum(r.get('basis')=='ACTUAL' for r in val)} for key,val in source_sets.items()},
            'actual':len(actual),'quoted':len(quoted),'actualWithNet':len(priced),'actualWithoutNet':len(actual)-len(priced),
            'actualOperationalWithNet':len(eligible),'excludedFromOperationalMoney':len(priced)-len(eligible),
            'archived':len(archived),'overrides':len(overrides),
            'caution':'Coverage checks bundled rows and current PostgreSQL state, not an exhaustive verification against all original PDFs and external invoices. Date, filters, quotation alternatives and missing NET values can change charts.'}
