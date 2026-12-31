"""1C77 — Job › Analysis: the filters in one row and the suppliers in the key under the chart (a bigger chart);
"Open J-41" opens that job AT the fee the price came from; Packing List › Photos (a package's photos, a container's);
Shipping › Lorry Quotes (the hauliers' lorry rates with their validity and availability, compared). Synthetic data only."""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
passed = 0


def check(name, ok, info=''):
    global passed
    if not ok:
        raise AssertionError('FAIL %s %s' % (name, str(info)[:400]))
    passed += 1


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


ja, jacss = read('web/job_analysis.js'), read('web/job_analysis.css')
wb, wbcss, qhtml, idx = read('web/quotation_workbench.js'), read('web/quotation_workbench.css'), read('web/quotation_workbench.html'), read('web/index.html')
notify = read('web/bm_notify.js')
srv = read('server.py')

# ── Analysis ─────────────────────────────────────────────────────────────────────────────────────────────────────
check('Analysis: one row of controls (period · route · quotes / invoices) — no supplier chips in it',
      'const filters=`<div class="ja-filters">${periodSeg()}' in ja and "const filters=`<div class=\"ja-filters\">${periodSeg()}${kindSeg()}</div>`;" in ja
      and not re.search(r'ja-filters">[^`]*ja-sups', ja))
check('… the suppliers sit with the marks in the key under the chart (a thin rule between); "◆ This job" said once',
      'const keyRow=(chips,legend)=>' in ja and 'class="ja-keysep"' in ja and 'legendHtml([],false,true)' in ja and 'S.show.now&&!noNow' in ja
      and 'html body .ja .ja-keyrow{display:flex;flex-wrap:wrap' in jacss)
check('… on a short window with a price open, the marks give way — the suppliers stay',
      'html body .ja .ja-body.sel .ja-right .ja-keysep{display:none}' in jacss)
check('… the headings fit one line ("a fair price for this trip?", "click a point or a price")',
      "'a fair price for this trip?'" in ja and '<b>click a point or a price</b>' in ja)
check('the prices can be typed in Analysis too (Edit prices: the same change as in the worksheet, saved the same way)',
      "data-ja=\"edit\"" in ja and 'api.setBid(t.dataset.row,t.dataset.sid,' in ja and 'setBid:(rid,sid,key,value)=>' in wb and ('canEdit:()=>!!doc&&!isFinalLocked()' in wb or 'canEdit:()=>jaEditable(),' in wb))   # 1C79: one rule, jaEditable

# ── "Open J-41" → that fee ───────────────────────────────────────────────────────────────────────────────────────
check('"Open J-…" carries the job, the fee row and the supplier of the price (Q<job>:<fee>:<supplier>)',
      "out.push({href:'index.html#open=quotation:'+m[1]+(m[2]?'&fee='+m[2]:'')+(m[2]&&m[3]?'&sup='+m[3]:'')" in ja)
check('… the hub hands them to the job page (only these two words, ids only)',
      any(f"/^#open=({k}):([a-f0-9-]{{36}})((?:&(?:fee|sup)=[A-Za-z0-9_-]{{1,64}}){{0,2}})$/i" in notify for k in ('verification|quotation', 'verification|quotation|quote', 'verification|quotation|quote|price'))   # 1C85: + quote, 1D30: + price
      and "f.src=base+'#quote='+ref+(/^(?:&(?:fee|sup)=[A-Za-z0-9_-]{1,64}){1,2}$/.test(at||'')?at:'')" in notify)
check('… the job opens at that fee: scrolled to the middle, the row lit, the supplier\'s rate ringed until a click',
      'const QUOTE_HASH=/^#quote=([a-f0-9-]{36})(?:&fee=([A-Za-z0-9_-]{1,64}))?(?:&sup=([A-Za-z0-9_-]{1,64}))?$/i;' in wb
      and "function focusFee(rid,sid)" in wb and "scrollIntoView({block:'center'" in wb and "document.addEventListener('pointerdown',off,true)" in wb
      and '#sectionList tr>td.qx-goto-cell{animation:qxGotoPulse' in wbcss and "toast('That fee is no longer in this job')" in wb)
m = re.search(r'const QUOTE_HASH=(/.*?/i);', wb)
check('… a hash with anything else is not taken', m is not None)
if m:
    rx = re.compile(m.group(1)[1:-2], re.I)
    good = '#quote=3f2a1b4c-0000-4000-8000-1234567890ab&fee=7d1e2f30-0000-4000-8000-1234567890ab&sup=s_2'
    check('… the fee link is read; a script in it is not', rx.match(good) and not rx.match(good + '<script>') and not rx.match('#quote=x&fee=1'))

# ── Packing List › Photos ────────────────────────────────────────────────────────────────────────────────────────
pp, ppcss, pg = read('web/packing_photos.js'), read('web/packing_photos.css'), read('web/packing_page.js')
check('Packing List: a page for the photos (1C80: "Packages", a page of the open list)', "LIST=['draft','analysis','advice','combine','load','pack','photos']" in pg
      and 'data-tab="photos"' in pg)
check('… containers & lorries, the shipment, and a card a package — photos added (several, or dropped), captioned, moved, put first, opened large, removed (asked twice)',
      all(x in pp for x in ('data-pkp-addalbum="Container"', 'data-pkp-addalbum="Lorry"', "pkgCard(x,edit)", 'multiple data-pkp-file', "host.addEventListener('drop'",
                            'data-pkp-cap=', 'data-pkp-target=', 'data-pkp-move="first"', 'class="pkp-lb"', "t.dataset.arm!=='1'")))
check('… a photo is made small in the browser before it is sent (longest side 2000 px)', 'k=Math.min(1,2000/Math.max(w,h))' in pp)
check('… the photo counts are read (1C80: the Photos button on every Shipments row is gone — Overview says how many)', 'data-photos=' not in pg and "/api/quotation-packing-photos/counts" in pg)
check('… the packing files load fresh', re.search(r"const V='1C(7[7-9]|[89]\d)'", read('web/packing_view.js')) and re.search(r'packing_photos\.js\?v=1C(7[7-9]|[89]\d)', read('web/quotation_packing_list.html')))
check('… the API: same access as the Packing List (/api/quotation-…), 8 MB, a photo checked by its bytes',
      "if url.startswith('/api/quotation-packing-photos'):" in srv and "packing_photos.MAX_FILE" in srv and 'def _sniff(blob):' in read('backend/packing_photos.py'))

# ── Shipping › Lorry Quotes ──────────────────────────────────────────────────────────────────────────────────────
lv, lq, lqcss, nav = read('web/lorry_view.js'), read('web/lorry_quotes.js'), read('web/lorry_quotes.css'), read('web/left_nav.js')
check('Lorry Quotes in the menu: Shipping › Work Orders, Packing List, Deliveries, Lorry Quotes (computer, phone, Ctrl K)',
      ("wo:['workorder','packing','delivery','lorry']" in nav or "quote:['quotation','verification','lorry','request']" in nav) and ("lorry:'Lorry Quotes'" in nav or "lorry:'Quote Data'" in nav) and "lorry:'quotedata'" in nav
      and ("views:['workorder','packing','delivery','lorry']" in read('web/bm_phone_bar.js') or "views:['quotation','verification','lorry']" in read('web/bm_phone_bar.js'))   # 1C84: under Procurement
      and "{k:'lorry',label:'Lorry quotes',url:'/api/quotation-lorry-quotes'" in read('web/bm_find.js') and "id:'compare'" in read('web/bm_find.js'))
check('… the page loads with the hub (lorry_view.js) and its files the first time it is opened',
      re.search(r'lorry_view\.js\?v=1C(7|8|9)', idx) and ("'lorry_quotes.js?v='+V" in lv or "'lorry_quotes.js'+Q('lorry_quotes.js')" in lv) and re.search(r"window\.BMLorryView=\{show,hide,go(,open)?[,}]", lv)
      and re.search(r'left_nav\.js\?v=1C(7|8)\d', idx) and re.search(r'bm_phone_bar\.js\?v=1C(7|8)\d', idx) and re.search(r'bm_find\.js\?v=1C(7[7-9]|8\d)', idx))
check('… another page opened by code: this one steps aside', "/\\bbm-(quotation|packing|request|workorder|delivery)-active\\b/" in lv)
check('Compare: a lorry (written any way: 10T lorry · 10 ton lorry · 10T 24ft), per trip and per day apart, the suppliers as bars',   # 1D20: on the page of the route
      "const k=o.rk+'#'+o.vk+'#'+o.per;" in lq and 'function rankHtml(g,L)' in lq and 'L.parse(raw)' in lq)
check('… the lowest is a rate that can be used: still valid, the lorry not "not available"; an expired one never counts',
      "use:usableState(st)&&l.availability!=='Not available'" in lq and "g.low=use[0]||null" in lq and 'if(o.use&&!o.odd&&!m.has(o.sk))' in lq)
check('Quotations: validity said plainly (Valid until · Ends in 9 days · Expired · From), Edit · Renew · Delete (asked twice)',
      all(x in lq for x in ('Valid until ${esc(dlabel(q.validUntil))}', 'Ends in ${left} days', 'Expired ${esc(dlabel(q.validUntil))}', 'data-lq-renew=', 'data-lq-edit=', 'data-lq-del=', 'Delete — sure?')))
check('the form: type, Enter, next — Enter in the last box adds a line, Ctrl+S saves, Esc asks before losing changes',
      "if(e.key==='Enter'&&t.matches('.lq-lrow [data-f]')" in lq and "(e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'" in lq and 'data-lq-discard' in lq
      and 'function keep(t)' in lq)
check('… Valid until is quick to set (1M · 3M · 6M · 1Y)', 'data-lq-valid="${n}"' in lq and 'function addMonths(iso,n)' in lq)
check('… Export: every rate as an Excel file', 'async function csv()' in lq and "T.excel('Lorry quotes '" in lq)
check('the API: /api/quotation-lorry-quotes (same access as the other Shipping pages), errors said, two people at once told',
      "if url.startswith('/api/quotation-lorry-quotes'):" in srv and "lorry_quotes.QuoteError as exc:return self.respond(409 if 'a moment ago'" in srv)
check('Insights: suppliers ranked, a matrix, the validity on a timeline, the rates over time (1C78: the list of findings is gone, asked for)',
      all(x in lq for x in ('class="lq-sups"', 'function matrixHtml(M,col)', 'function timelineHtml(col,', 'function trendHtml(key,')) and 'function insightNotes(M)' not in lq)
check('Plan a trip: route, date, a lorry or the cargo weight → each supplier\'s total (one 20T or two 10T, whichever costs less), valid on that date, the cheapest and by how much',
      all(x in lq for x in ('function planModel()', 'okDate=(!q.validFrom||q.validFrom<=d)&&q.validUntil>=d', "cands.push(opt([{x:B,n:nB},{x:Sm,n:Math.ceil(rem/Sm.t-1e-9)}]))", 'is the cheapest, RM ${money(fair[1].total-lo.total)} less than', 'that cannot be used for this trip')))
check('Terms on a quotation: toll & permits, free waiting, waiting per hour, payment days — shown beside the rates',
      "name=\"terms.toll\"" in lq and 'function termsWords(t)' in lq and "TOLL = ('Included', 'At cost', 'Not stated')" in read('backend/lorry_quotes.py'))
for f in ('web/lorry_quotes.js', 'web/lorry_view.js', 'web/lorry_quotes.css', 'web/packing_photos.js', 'web/packing_photos.css'):
    check('English only on the page: ' + f, not re.search(r'[　-鿿가-힯]', read(f)))

import lorry_quotes as LQ  # noqa: E402
for bad, word in [({'supplier': 'X', 'validUntil': '2027-01-01', 'lines': [{'vehicle': '10T', 'rate': 1}]}, 'supplier'),
                  ({'supplier': 'Example Haulage', 'lines': [{'vehicle': '10T', 'rate': 1}]}, 'Valid until'),
                  ({'supplier': 'Example Haulage', 'validUntil': '2027-13-01', 'lines': [{'vehicle': '10T', 'rate': 1}]}, 'not a date'),
                  ({'supplier': 'Example Haulage', 'validUntil': '2027-01-01', 'lines': [{'rate': 900}]}, 'which lorry'),
                  ({'supplier': 'Example Haulage', 'validUntil': '2027-01-01', 'lines': [{'vehicle': '20T', 'rate': '12x'}]}, 'not an amount'),
                  ({'supplier': 'Example Haulage', 'validUntil': '2027-01-01', 'validFrom': '2027-02-01', 'lines': [{'vehicle': '20T', 'rate': 1}]}, 'before'),
                  ({'supplier': 'Example Haulage', 'validUntil': '2027-01-01', 'lines': [{'vehicle': '20T'}]}, 'rate of at least one')]:
    try:
        LQ.clean_quote(bad)
        check('refused: ' + word, False, bad)
    except LQ.QuoteError as e:
        check('refused: ' + word, word.lower() in str(e).lower(), str(e))
t = LQ.clean_quote({'supplier': 'Example Haulage', 'validUntil': '2027-01-31', 'terms': {'toll': 'At cost', 'waitFree': '2', 'waitRate': 'RM 50', 'payDays': '30'}, 'lines': [{'vehicle': '10T', 'rate': 1}]})['terms']
check('… terms kept as numbers; an unknown toll word is "Not stated"', t == {'toll': 'At cost', 'waitFree': 2, 'waitRate': 50.0, 'payDays': 30}
      and LQ.clean_quote({'supplier': 'Example Haulage', 'validUntil': '2027-01-31', 'terms': {'toll': 'maybe'}, 'lines': [{'vehicle': '10T', 'rate': 1}]})['terms']['toll'] == 'Not stated', t)
c = LQ.clean_quote({'supplier': ' Example  Haulage ', 'validUntil': '2027-01-31', 'lines': [{'vehicle': '10T lorry', 'rate': 'RM 1,200.50', 'per': 'Week', 'availability': 'Maybe'}, {}, {'vehicle': 'CNC', 'rate': ''}]})
check('… cleaned: spaces, "RM 1,200.50" → 1200.5, an unknown unit → Trip, an unknown availability → Available, empty rows left out',
      c['supplier'] == 'Example Haulage' and c['lines'][0]['rate'] == 1200.5 and c['lines'][0]['per'] == 'Trip' and c['lines'][0]['availability'] == 'Available'
      and len(c['lines']) == 2 and c['lines'][1]['rate'] is None, c)
check('… valid / ending soon / expired / not yet', [LQ.state({'validUntil': '2027-01-31'}, '2026-12-14'), LQ.state({'validUntil': '2026-12-20'}, '2026-12-14'),
                                                    LQ.state({'validUntil': '2026-12-13'}, '2026-12-14'), LQ.state({'validFrom': '2027-01-01', 'validUntil': '2027-03-01'}, '2026-12-14')]
      == ['valid', 'soon', 'expired', 'future'])

if os.environ.get('BM_V157A_DB_TESTS') == '1' and os.environ.get('BM_TEST_SQLITE'):
    actor = {'id': 1, 'username': 'qa', 'display_name': 'QA'}
    # packing photos on a saved list
    import packing_history  # noqa: E402
    import packing_photos as PP  # noqa: E402
    saved = packing_history.save({'label': 'PB1234 Photo test', 'packages': [{'id': 'C-1', 'n': 1, 'desc': 'CRATE', 'kgEach': 100, 'L': 1, 'W': 1, 'H': 1},
                                                                            {'id': 'C-2', 'n': 1, 'desc': 'CASE', 'kgEach': 50, 'L': 1, 'W': 1, 'H': 1}]}, None)
    try:
        from PIL import Image
        b = io.BytesIO()
        Image.new('RGB', (64, 48), (30, 90, 160)).save(b, format='JPEG')
        jpg = b.getvalue()
    except Exception:  # noqa: BLE001
        jpg = None
    if jpg:
        lid = saved['id']
        import time  # noqa: E402

        def _again(fn, *a, **kw):
            # the TEST database is one SQLite file shared with nothing else, but its stub can report "database is locked"
            # for a moment after another connection closed; on PostgreSQL this does not happen
            for k in range(20):
                try:
                    return fn(*a, **kw)
                except Exception as e:  # noqa: BLE001
                    if 'locked' not in str(e) or k == 19:
                        raise
                    time.sleep(0.25)
        for _n in ('get', 'add_photo', 'edit_photo', 'remove_photo', 'save_albums', 'photo_bytes'):
            setattr(PP, _n, (lambda f: (lambda *a, **kw: _again(f, *a, **kw)))(getattr(PP, _n)))
        _again(PP.get, lid)
        r = PP.add_photo(lid, jpg, 'pkg:C-1', 'c1.jpg', 'Before closing', actor)
        pid = r['photo']['id']
        check('packing photo: added to package C-1, with a preview (TEST database)', r['set']['photos'][0]['target'] == 'pkg:C-1' and PP.photo_bytes(lid, pid, thumb=True)[2])
        again = PP.add_photo(lid, jpg, 'pkg:C-1', 'c1.jpg', '', actor)
        check('… the same picture on the same package is kept once', len(again['set']['photos']) == 1)
        try:
            PP.add_photo(lid, jpg, 'pkg:C-9', 'x.jpg', '', actor)
            check('… a package not on the list is refused', False)
        except PP.PhotoError as e:
            check('… a package not on the list is refused', 'C-9' in str(e))
        try:
            PP.add_photo(lid, b'<html>' + b'x' * 400, 'list', 'x.jpg', '', actor)
            check('… a file that is not a photo is refused', False)
        except PP.PhotoError:
            check('… a file that is not a photo is refused', True)
        s1 = PP.save_albums(lid, [{'name': 'Container 1 — 40HC', 'kind': 'Container', 'note': 'Seal EX-0001'}], actor)
        aid = s1['albums'][0]['id']
        s2 = PP.edit_photo(lid, pid, {'target': 'box:' + aid, 'caption': 'Inside, loaded'}, actor)
        check('… moved to the container, captioned', s2['photos'][0]['target'] == 'box:' + aid and s2['photos'][0]['caption'] == 'Inside, loaded')
        s3 = PP.save_albums(lid, [], actor)
        check('… the container taken off: its photo stays, under the shipment', s3['photos'][0]['target'] == 'list')
        s4 = PP.remove_photo(lid, pid, actor)
        check('… removed', s4['photos'] == [])

    # lorry quotes
    q = LQ.create({'supplier': 'Example Haulage', 'ref': 'EH-1', 'validUntil': '2030-01-31', 'lines': [{'vehicle': '10T lorry', 'from': 'EXAMPLE SITE', 'to': 'EXAMPLE PORT', 'rate': 1200}]}, actor)
    check('lorry quote saved and read back (TEST database)', LQ.get(q['id'])['lines'][0]['rate'] == 1200.0 and q['state'] == 'valid')
    q2 = LQ.update(q['id'], dict(q, validUntil='2020-01-31', stamp=q['updatedAt']), actor)
    check('… changed: expired now', q2['state'] == 'expired')
    try:
        LQ.update(q['id'], dict(q, stamp='an old stamp'), actor)
        check('… two people at once: the second is told', False)
    except LQ.QuoteError as e:
        check('… two people at once: the second is told', 'a moment ago' in str(e))
    LQ.delete(q['id'], actor)
    try:
        LQ.get(q['id'])
        check('… deleted', False)
    except KeyError:
        check('… deleted', True)

print('%d checks passed' % passed)
