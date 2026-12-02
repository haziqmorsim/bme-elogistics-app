"""V164E tests: inclusive quotation prices ("FOB charges incl. THC, B/L …") in AI Verification matching,
and the inclusive-price + cost-per-unit wiring. Offline only (no database writes)."""
import json, os, re, subprocess, sys
passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:300])


def read(f):
    return open(f, encoding='utf-8').read()


import invoice_verification as v
import quotation_board as qb


def quote(thc_bid=None, includes=('THC', 'B/L fee', 'EDI', 'Seal fee')):
    return {'meta': {}, 'suppliers': [{'id': 'A', 'name': 'ABC'}], 'sections': [{'name': 'Origin', 'rows': [
        {'id': 'fob', 'name': 'FOB charges', 'bids': {'A': {'rate': '1000', 'qty': '1', 'uom': 'LOT', 'includes': list(includes)}}},
        {'id': 'thc', 'name': 'THC', 'bids': {'A': thc_bid or {'rate': '', 'qty': '', 'uom': '', 'notApplicable': True, 'includedIn': 'fob'}}},
        {'id': 'of', 'name': 'Ocean freight 40HC', 'bids': {'A': {'rate': '2600', 'qty': '1', 'uom': 'CONTAINER'}}}]}]}


def invoice(thc=700):
    return {'fees': [{'description': 'TERMINAL HANDLING CHARGES 40HC', 'netRM': thc, 'quantity': 1, 'uom': 'UNIT'},
                     {'description': 'BILL OF LADING FEE', 'netRM': 200, 'quantity': 1},
                     {'description': 'EDI FEE', 'netRM': 50}, {'description': 'SEAL CHARGES', 'netRM': 50},
                     {'description': 'OCEAN FREIGHT 40HC', 'netRM': 2600}, {'description': 'TOLL CHARGES', 'netRM': 80}]}


rows = v.quote_rows(quote(), 'A')
check('quote rows carry the inclusive list; a covered row is not a separate price', [(r['id'], r['includes']) for r in rows] == [('fob', ['THC', 'B/L fee', 'EDI', 'Seal fee']), ('of', [])], rows)
check('inclusive list is cleaned (dedupe, length, type)', v._clean_includes(['THC', 'thc', ' B/L  fee ', 'x' * 99, 5, None]) == ['THC', 'B/L fee', 'x' * 60, '5'])
check('non-list includes ignored', v._clean_includes('THC') == [])

out = v.preview(invoice(), quote(), 'A')
by = {l['description'][:6]: l for l in out}
check('THC / B/L / EDI / seal link to the inclusive FOB price', all(by[k]['quoteRowId'] == 'fob' and by[k]['matchBasis'] == 'included' for k in ('TERMIN', 'BILL O', 'EDI FE', 'SEAL C')), [(l['description'][:10], l['quoteRowId'], l['matchBasis']) for l in out])
check('combined NET equal to the inclusive price: no price variance', not any('PRICE_VARIANCE' in by[k]['flags'] for k in ('TERMIN', 'BILL O', 'EDI FE', 'SEAL C')), [by[k]['flags'] for k in by])
check('included links are not low confidence', not any('LOW_CONFIDENCE_QUOTE_MATCH' in by[k]['flags'] for k in ('TERMIN', 'BILL O', 'EDI FE', 'SEAL C')))
check('ocean freight still matches its own line', by['OCEAN ']['quoteRowId'] == 'of' and by['OCEAN ']['matchBasis'] == 'name')
check('a charge outside the inclusive list stays unquoted', by['TOLL C']['quoteRowId'] == '' and 'UNMATCHED_FEE' in by['TOLL C']['flags'])

out = v.preview(invoice(thc=750), quote(), 'A')
check('combined NET above the inclusive price: every linked fee needs review', all('PRICE_VARIANCE' in l['flags'] for l in out[:4]), [l['flags'] for l in out[:4]])

out = v.preview(invoice(), quote(thc_bid={'rate': '700', 'qty': '1', 'uom': 'UNIT'}), 'A')
check('a THC the supplier priced separately matches that price, not the inclusive one', out[0]['quoteRowId'] == 'thc' and out[0]['matchBasis'] == 'name', (out[0]['quoteRowId'], out[0]['matchBasis']))

two = quote()
two['sections'][0]['rows'].append({'id': 'loc', 'name': 'Local charges', 'bids': {'A': {'rate': '500', 'qty': '1', 'uom': 'LOT', 'includes': ['THC']}}})
out = v.preview(invoice(), two, 'A')
check('two inclusive prices both covering THC: a person decides', out[0]['quoteRowId'] == '', out[0]['quoteRowId'])

peers = [{'id': '1', 'quoteRowId': 'fob', 'netRM': 700}, {'id': '2', 'quoteRowId': 'fob', 'netRM': 300}]
fob = next(r for r in v.quote_rows(quote(), 'A') if r['id'] == 'fob')
check('bundle_combined_ok sums all linked fees', v.bundle_combined_ok(peers[0], fob, peers) and not v.bundle_combined_ok(peers[0], fob, peers[:1]))
check('bundle check needs an inclusive price', not v.bundle_combined_ok(peers[0], dict(fob, includes=[]), peers))
check('evaluate_fee without peers keeps the old behaviour', 'PRICE_VARIANCE' in v.evaluate_fee(dict(peers[0], description='THC', netRM=700), fob))

check('finalize accepts a charge covered by an inclusive price', qb._bid_is_complete({'notApplicable': True, 'includedIn': 'fob'}) and not qb._bid_is_complete({'notApplicable': True}))

# ── front-end wiring
wb = read('web/quotation_workbench.html')
check('inclusions script loads before the workbench (installer)', wb.index('quote_inclusions.js') < wb.index('quotation_workbench.js') and 'quote_inclusions.css' in wb)
qw = read('web/quotation_workbench.js')
check('workbench installs the inclusions hooks', 'window.BMInclusionsInstall' in qw and 'qi.afterRender()' in qw and 'qi.afterQa(c)' in qw)
qi = read('web/quote_inclusions.js')
check('inclusions: parser, presets, covered rows, double-charge warning', all(x in qi for x in ('function parseIncludes', 'PRESETS', 'function coveredRows', 'possible double charge', 'function sweepOrphans')))
iv = read('web/invoice_verification.js')
check('verification compares the combined NET with the inclusive price', 'bundleOk' in iv and 'Covered by' in iv and "r.matchBasis==='included'" in iv)
mp = read('web/insights_map3d.js')
check('cost map: cost per km / kg / tonne / m³ / container / trip', all(x in mp for x in ('function measureOf', 'function unitStats', 'data-k="unit"', 'data-v="km"', 'data-v="m3"', 'data-v="trip"')))
check('shipment weight counted once per shipment', "scope:'ship',key:shipKey(r)" in mp and 'U.v=Math.max(U.v,m.v)' in mp)

node = subprocess.run(['node', '-e', r'''
global.document={addEventListener(){},querySelector(){return null},getElementById(){return null},body:{}};global.MutationObserver=class{observe(){}};global.window={};global.CSS={escape:x=>x};
require('./web/quote_inclusions.js');window.BMInclusionsInstall({get doc(){return null},esc:x=>x,toast(){},MONEY:x=>x,price(){return null},qxSnapshot(){},isFinalLocked(){return false},changed(){},renderTotals(){},renderSections(){},QA(){},qaTargetSid(){}});
const Q=window.BMQuoteInclusions;console.log(JSON.stringify(['FOB CHARGES (INCL THC, BL FEE, EDI & SEAL)','Local charges inclusive of THC/BL/EDI/VGM','All-in ocean freight including BAF, CAF and LSS','ALL IN (lump sum)','Customs clearance (including K2 declaration, permit) excluding inspection','D/O fee'].map(Q.parseIncludes)))'''],
                      capture_output=True, text=True) if subprocess.run(['node', '--version'], capture_output=True).returncode == 0 else None
if node:
    got = json.loads(node.stdout.strip() or '[]')
    check('parse inclusive wording', got == [['THC', 'B/L fee', 'EDI', 'Seal fee'], ['THC', 'B/L fee', 'EDI', 'VGM'], ['BAF', 'CAF', 'LSS'], [], ['Customs clearance', 'Permit'], []], (got, node.stderr[:200]))

print(f'V164E TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
