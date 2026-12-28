"""1D19 · Quote Data: the Excel file of what the page shows; a quotation that starts later is not valid now; Import / Export /
Domestic from the two places when the quotation does not say it; several quotations scanned one after another; a form with
something in it is not left without asking. Synthetic data only."""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, 'backend'), ROOT]
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:600])


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


import access_control as access      # noqa: E402
import quote_data_export as xl      # noqa: E402
import quote_records as qr      # noqa: E402
import route_side      # noqa: E402

srv, page, lorry, view, lview = read('server.py'), read('web/quote_records.js'), read('web/lorry_quotes.js'), read('web/request_view.js'), read('web/lorry_view.js')

# ── the Excel file
try:
    import openpyxl
except ImportError:
    openpyxl = None
if openpyxl:
    blob = xl.make({'sheets': [
        {'name': 'Compare: A/B', 'title': 'TOWN A to TOWN B', 'sub': 'For 6 CBM', 'note': 'A note that says what is in it. ' * 6, 'columns': [{'t': 'Compared', 'w': 30}, {'t': 'Alpha\nQ1', 'k': 'money'}, {'t': 'Beta\nQ2', 'k': 'money'}],
         'rows': [{'c': ['By equipment'], 's': 'head'}, ['40HC', {'v': 4950, 'low': True}, '5,200.50'], {'c': ['Total', 4950, 5200.5], 's': 'total'}, ['Valid until', {'v': '2027-06-30', 'k': 'date'}, {'v': 'no end date', 'k': 'date'}]]},
        {'name': 'Compare: A/B', 'columns': ['Text', 'More'], 'filter': True, 'rows': [['=HYPERLINK("http://example.test","x")', '+60 12-345 6789'], ['-x', '@SUM(A1)'], ['a\x07b', None]]}]})
    wb = openpyxl.load_workbook(io.BytesIO(blob))
    a, b = wb.worksheets
    check('two sheets of the same name get names of their own, without the signs Excel refuses', [w.title for w in wb] == ['Compare A B', 'Compare A B 2'], [w.title for w in wb])
    check('the logo is on every sheet', all(len(w._images) == 1 for w in wb))
    check('the title, what it is, the headings', a['B1'].value == 'TOWN A to TOWN B' and a['A2'].value == 'For 6 CBM' and a['B5'].value == 'Alpha\nQ1')
    check('numbers are numbers, dates are dates, words stay words', a['C7'].value == 5200.5 and a['C7'].data_type == 'n' and a['B9'].is_date and a['C9'].value == 'no end date', [a['C7'].value, a['B9'].value])
    check('the lowest of a row is told by its lettering, not by a coloured cell', a['B7'].font.b and a['B7'].font.color.rgb.endswith('0F6B46') and not a['C7'].font.b)
    check('no coloured bands anywhere (asked for every print)', all(c.fill.fill_type is None for w in wb for r in w.iter_rows() for c in r))
    check('lines round every cell of the table', all(getattr(a.cell(r, c).border, s).style for r in range(7, 10) for c in range(1, 4) for s in ('left', 'right', 'top', 'bottom')))
    check('the headings are repeated on every page, one page wide', a.print_title_rows == '$5:$5' and a.page_setup.fitToWidth == 1 and a.sheet_properties.pageSetUpPr.fitToPage and a.freeze_panes == 'A6')
    check('text that begins like a formula stays text', b['A6'].data_type == 's' and b['A6'].quotePrefix and b['A6'].value.startswith('=HYPERLINK') and b['B6'].value == '+60 12-345 6789' and b['A7'].quotePrefix and b['B7'].data_type == 's')
    check('signs a workbook cannot hold are left out', b['A8'].value == 'ab', repr(b['A8'].value))
    check('a list can be filtered', b.auto_filter.ref == 'A5:B8', b.auto_filter.ref)
    for bad, why in (({}, 'nothing'), ({'sheets': [{'columns': []}]}, 'no column'), ({'sheets': [{'columns': ['A'], 'rows': [['x']] * (xl.MAX_ROWS + 1)}]}, 'too long')):
        try:
            xl.make(bad)
            check('refused: ' + why, False)
        except ValueError:
            check('refused: ' + why, True)
check('a file name every system keeps', xl.file_name('Quote records A/B: “C”\r\nX') == 'Quote records A B C X.xlsx', xl.file_name('Quote records A/B: “C”\r\nX'))
check('the file needs only sight of Quote Data', access.modules_for('/api/quote-data/export', 'POST') == ('quotedata',) and "url=='/api/quote-data/export':level='view'" in srv)

# ── not valid yet
T = '2026-06-15'
rec = {'validFrom': '2026-07-01', 'validUntil': '2026-12-31'}
check('a quotation that starts later', qr.starts_later(rec, T) and not qr.starts_later({**rec, 'validFrom': T}, T) and not qr.starts_later({'validUntil': '2026-12-31'}, T))
check('… withdrawn or ended is not “later”', not qr.starts_later({**rec, 'withdrawn': True}, T) and not qr.starts_later({'validFrom': '2026-07-01', 'validUntil': '2026-06-01'}, T))
real = qr.listing
base = {'supplier': 'Example Haulage', 'origin': 'TOWN A', 'destination': 'TOWN B', 'state': 'Valid'}
try:
    qr.listing = lambda: [{**base, 'id': '1', 'createdAt': '2026-01-01'}, {**base, 'id': '2', 'createdAt': '2026-05-01', 'future': True}, {**base, 'id': '3', 'supplier': 'Other', 'createdAt': '2026-02-01', 'future': True}]
    got = {x['supplier']: x['id'] for x in qr.for_route('Town A', 'Town B')}
    check('for a route: the one usable today before the one that starts later', got == {'Example Haulage': '1', 'Other': '3'}, got)
finally:
    qr.listing = real
pick, bench = read('web/job_lorry_pick.js'), read('web/quotation_workbench.js')
check('a job says it too: the lorry rates and Start a job', pick.count("r.future?'future':r.state==='Valid'") == 2 and "r.state==='future'||r.future?1:0" in bench and 'not valid yet, from' in bench)

# ── Import, Export or Domestic from the places
way = lambda o, d, **k: route_side.trade({'origin': o, 'destination': d, **k})      # noqa: E731
check('from abroad: Import; to abroad: Export; inside: Domestic', [way('Shanghai', 'Port Klang'), way('Port Klang', 'Tokyo'), way('Port Klang', 'Penang')] == ['Import', 'Export', 'Domestic'])
check('… by the ports when the places are not known', way('EXAMPLE SITE', 'EXAMPLE MILL', pol='Hamburg', pod='Port Klang') == 'Import')
check('… nothing when it cannot be told', way('EXAMPLE SITE', 'Port Klang') == '' and way('Shanghai', 'Tokyo') == '')
r = route_side.fill_direction({'record': {'origin': 'Shanghai', 'destination': 'Port Klang'}, 'text': {'record': {'origin': 'Port Klang', 'destination': 'Tokyo', 'direction': 'Import'}}})
check('only what the quotation leaves open is filled in', r['record']['direction'] == 'Import' and r['text']['record']['direction'] == 'Import')
check('both readings go through it', srv.count('route_side.fill_direction(') == 2)

# ── one place written two ways (the same table is in tests/javascript/test_v1d19.js: the page and the server agree)
for key, *names in [
        ('SHANGHAI', 'Shanghai', 'SHANGHAI', 'Shanghai, China', 'Shanghai, P.R. China', 'Port of Shanghai', 'Shanghai Port', 'Shanghai Sea Port', 'Shanghai (CNSHA)', ' shanghai ,  china '),
        ('PENANG', 'Penang', 'Penang, Malaysia', 'Port of Penang', 'PENANG PORT'),
        ('JOHORBAHRU', 'Johor Bahru', 'Johor Bahru, Johor', 'Johor Bahru, Johor, Malaysia'),
        ('PORTKLANG', 'Port Klang', 'PORT KLANG, MALAYSIA', 'Port Klang (West)'), ('KLANG', 'Klang'), ('JOHOR', 'Johor'), ('BUTTERWORTH', 'Butterworth, Penang'),
        ('SHANGHAIAIRPORT', 'Shanghai Airport'), ('CHINA', 'China'), ('PORT', 'Port'),
        ('BOILERMECHSUBANG', 'Boilermech, Subang', 'Subang', 'Subang Jaya, Selangor', 'Boilermech Sdn. Bhd., Subang', 'BOILER MECH SDN BHD', 'Boilermech Engineering, Lot 1, Jalan Subang 2, 40000 Subang Jaya'),
        ('PTBOILERMECHINDONESIA', 'PT Boilermech Indonesia'), ('BOILERMECHYARDKLANG', 'Boilermech Yard, Klang'), ('SUBANGAIRPORT', 'Subang Airport'), ('', '', ' , ')]:
    bad = [(n, qr.place_key(n)) for n in names if qr.place_key(n) != key]
    check('place: ' + (key or 'nothing'), not bad, bad)
rows = [{'id': i, 'supplier': f'Supplier {i} Example', 'origin': o, 'destination': d, 'state': 'Valid', 'createdAt': '2026-12-01'} for i, (o, d) in enumerate([
    ('Shanghai, China', 'Port Klang'), ('Port of Shanghai', 'Port Klang, Malaysia'), ('Shanghai', 'Penang'), ('Penang Port', 'Penang'), ('Penang', 'Penang Port')])]
keep, qr.listing = qr.listing, lambda: [dict(x) for x in rows]
try:
    check('a trip finds the quotations of its route however they write it', [x['id'] for x in qr.for_route('SHANGHAI', 'Port Klang')] == [0, 1], [x['id'] for x in qr.for_route('SHANGHAI', 'Port Klang')])
    check('from a port to its own town is not the way back', [x['id'] for x in qr.for_route('Penang Port', 'Penang')] == [3] and [x['id'] for x in qr.for_route('Penang', 'Penang Port')] == [4])
finally:
    qr.listing = keep

# ── Fixed Prices › Import from Excel
import datetime      # noqa: E402
import fixed_price_import as imp      # noqa: E402
import fixed_prices as fp      # noqa: E402


def refused(fn, *a):
    try:
        fn(*a)
    except fp.PriceError as exc:
        return str(exc)
    return ''


here = [{'id': '11111111-1111-1111-1111-111111111111', 'updatedAt': 's1', 'kind': 'Fumigation', 'name': 'Fumigation, 40ft container', 'supplier': 'Example Fumigation', 'rate': 300.0, 'unit': '40FT', 'validUntil': '2027-06-30', 'note': 'wooden cases'},
        {'id': '22222222-2222-2222-2222-222222222222', 'updatedAt': 's2', 'kind': 'Other service', 'name': 'Seal fee', 'supplier': 'Gamma Forwarding Example', 'rate': 15.0, 'unit': 'CONT', 'validUntil': '', 'note': ''}]
keep_list, fp.list_prices = fp.list_prices, lambda: [dict(x) for x in here]
try:
    csv_ = lambda t: imp.read(t.encode(), 'list.csv')      # noqa: E731
    g = csv_('Service,What is charged,Supplier,Price (RM),Per,Valid until,Note\nFumigation,"Fumigation, 40ft container",Example Fumigation,300.00,40ft container,30/6/2027,\n'
             'Insurance,Marine insurance,Example Insurance,"1,250.00",shipment,No end date,\nOther service,Seal fee,Gamma Forwarding Example,18,container,,\n,,,,,,\nPrices do not include SST.,,,,,,\n')
    st = [(x['row'], x['state']) for x in g['rows']]
    check('the rows of a price list: here already, new, another price; empty rows and notes are left out', st == [(2, 'same'), (3, 'new'), (4, 'change')], st)
    check('… the price it changes comes with it', g['rows'][2]['id'].startswith('2222') and g['rows'][2]['stamp'] == 's2' and g['rows'][2]['was']['rate'] == 15.0 and g['rows'][2]['price']['rate'] == 18.0)
    check('… 1,250.00 is 1250; no end date', g['rows'][1]['price']['rate'] == 1250.0 and g['rows'][1]['price']['validUntil'] == '' and g['rows'][1]['price']['unit'] == 'SHIPMENT')
    g = csv_('Description;Vendor;Rate;UOM\nFumigation, 40ft container;Example Fumigation;310;40FT\nSeal fee;Gamma Forwarding Example;15;container\nEDI fee;Gamma Forwarding Example;35;BL\nDocument fee;Gamma Forwarding Example;40,5;set\nHandling;Gamma Forwarding Example;RM 80 / shipment;\nEDI FEE;Gamma Forwarding Example;36;B/L\nCargo survey;;500;shipment\n')
    r = g['rows']
    check('a file without the service column takes the service of the price that is here', [x['state'] for x in r[:3]] == ['change', 'same', 'new'] and r[1]['price']['kind'] == 'Other service' and r[2]['price']['kind'] == 'Forwarder fee', [(x['state'], x['price']['kind']) for x in r[:3]])
    check('… and one without dates or notes leaves those that are here', r[0]['price']['validUntil'] == '2027-06-30' and r[0]['price']['note'] == 'wooden cases')
    check('"40,5" is not 405', r[3]['state'] == 'bad' and '40,5' in r[3]['why'], r[3])
    check('a price and its unit in one cell', r[4]['price']['rate'] == 80.0 and r[4]['price']['unit'] == 'SHIPMENT', r[4])
    check('the same price twice, and one without a supplier, say why they are not used', r[5]['why'] == 'The same as row 4' and 'supplier' in r[6]['why'], [r[5]['why'], r[6]['why']])
    if openpyxl:
        wb = openpyxl.Workbook()
        ws = wb.active
        for line_ in (['Price list'], [], ['Supplier', 'Item', 'Unit', 'Price', 'Expiry'], ['Gamma Forwarding Example', 'EDI fee', 'BL', 35, datetime.date(2027, 12, 31)], [None, 'Telex fee', 'BL', 50, '31 Mar 27']):
            ws.append(line_)
        ws.merge_cells('A4:A5')
        buf = io.BytesIO()
        wb.save(buf)
        r = imp.read(buf.getvalue(), 'list.xlsx')['rows']
        check('a merged supplier holds for every row it covers; dates however they are written', [x['price']['supplier'] for x in r] == ['Gamma Forwarding Example'] * 2 and [x['price']['validUntil'] for x in r] == ['2027-12-31', '2027-03-31'], [x['price'] for x in r])
        buf = xl.make({'sheets': [{'name': 'Fixed prices', 'title': 'Fixed prices', 'columns': [{'t': t} for t in ('Service', 'What is charged', 'Supplier')] + [{'t': 'Price (RM)', 'k': 'money'}, {'t': 'Per'}, {'t': 'Valid until', 'k': 'date'}, {'t': 'Note'}],
                                   'rows': [[x['kind'], x['name'], x['supplier'], x['rate'], fp._words(x['unit']), x['validUntil'] or 'No end date', x['note']] for x in here]}]})
        check('the file the page exports goes back in as it is', imp.read(buf, 'Fixed prices.xlsx')['counts'] == {'new': 0, 'change': 0, 'same': 2, 'bad': 0}, imp.read(buf, 'Fixed prices.xlsx')['counts'])
    check('what cannot be read says so', 'heading row' in refused(csv_, 'a,b\n1,2\n') and 'Excel file' in refused(imp.read, b'%PDF-1.4', 'x.pdf') and 'could not be opened' in refused(imp.read, b'PK\x03\x04 broken', 'x.xlsx') and 'no price under' in refused(csv_, 'Supplier,Price\n,\n'))
finally:
    fp.list_prices = keep_list
check('a typed price: 1,250.00 yes, 40,5 no', fp.clean_price({'kind': 'Insurance', 'supplier': 'Example', 'unit': 'shipment', 'rate': 'RM 1,250.00'})['rate'] == 1250.0 and '40,5' in refused(fp.clean_price, {'kind': 'Insurance', 'supplier': 'Example', 'unit': 'shipment', 'rate': '40,5'}))
check('nothing ticked is not saved', 'Tick' in refused(fp.save_many, [], {}) and 'Price 1' in refused(fp.save_many, [{'price': {'kind': 'Insurance'}}], {}))
check('importing needs Quote Data edit', access.modules_for('/api/quotation-fixed-prices/import', 'POST') == ('quotedata',) and access.modules_for('/api/quotation-fixed-prices/read', 'POST') == ('quotedata',))

# ── the pages
check('a form with something in it is not left without asking', 'function leaveThen(fn)' in page and 'Leave without saving?' in page and page.count('leaveThen(') >= 5 and "addEventListener('beforeunload'" in page)
check('several quotations, one after another, in both pages', 'data-qscan multiple' in page and 'async function qNext()' in page and 'data-lq-import multiple' in lorry and 'async function fqNext()' in lorry)
check('a file dropped on Quote records is taken', "host.addEventListener('drop'" in page and "host.addEventListener('dragover'" in page)
guard = read('web/bm_big_upload.js')
check('… and one dropped beside a box does nothing, on every page', "window.addEventListener('drop', stray)" in guard and 'e.defaultPrevented' in guard and 'input[type="file"]' in guard)
check('the shared tools load before both pages', "['quote_data_ui.js']),'quote_records.js'" in view and view.index('quote_data_tools.js') < view.index("'quote_data_ui.js'") and lview.count('quote_data_tools.js') >= 2 and lview.count("'quote_data_ui.js'") >= 2)
check('the page opened again stays on Fixed Prices', "t==='fixed'?fixed():t==='asked'?asked():show()" in lview and 'else tabNow()}' in lview)
check('a job’s trip opens Plan a trip', "if(msg.plan){S.plan.from=" in lorry and "openPage({p:'plan'})" in lorry)
check('the comparison of a route has every quotation of today, whatever the list is filtered to', 'const comparisons = once(r => cxGroups(r));' in page and 'const GG = comparisons(r)' in page)
check('Start a job opens with the route filled in', ' start:async pre=>' in bench and 'if(keep.o===undefined)keep.o=QS.pre.o' in bench and 'BMQuoteData.startJob' in page)
studio = read('web/lorry_studio.js')
check('the load planner closed while its lists are read: nothing is left to fill', studio.count('if(S!==me') == 4, studio.count('if(S!==me'))
ours = [read('web/quote_data_tools.js'), read('backend/quote_data_export.py'), read('backend/fixed_price_import.py'), read('web/fixed_prices.js'), page, lorry]
check('English only', not any(re.search(r'[\u3400-\u9fff]', t) for t in ours))

print(f'test_v1d19: {P} passed, {F} failed')
sys.exit(1 if F else 0)
