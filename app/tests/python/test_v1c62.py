"""1C62: a note under each photo step of a delivery (who and when, history, report, summary, viewer, AI Verification).
Synthetic data only (DO-EX-0001, WXY 1234); the database part runs only on the test database."""
import os
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:400])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


import deliveries as dl   # noqa: E402

# ── the note itself ────────────────────────────────────────────────────────────────────────────────────────────
n = dl._normalise({'stepNotes': {'pod': '  Signed by the site clerk\r\n\r\n\r\nStamp unclear  ', 'nope': 'x', 'arrival': ''}},
                  {'stepNotes': {'arrival': {'text': 'old', 'at': 't', 'by': 'A'}, 'unload': {'text': 'kept', 'at': 't', 'by': 'A'}}})['stepNotes']
check('line breaks kept (at most one empty line), spaces trimmed', n.get('pod', {}).get('text') == 'Signed by the site clerk\n\nStamp unclear', n)
check('an unknown step is ignored', 'nope' not in n)
check('an empty note removes it; other notes untouched', 'arrival' not in n and n.get('unload', {}).get('text') == 'kept', n)
check('at most 1,000 characters', len(dl._note_text('x' * 5000)) == 1000)
check('control characters removed', dl._note_text('a\x00b\x07c') == 'abc')
try:
    dl._normalise({'stepNotes': 'not a dict'}, {})
    check('invalid notes refused', False)
except ValueError:
    check('invalid notes refused', True)

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    actor = {'id': 1, 'displayName': 'Tester', 'role': 'admin', 'username': 'tester@example.test'}
    d = dl.save({'from': 'EXAMPLE TOWN', 'to': 'EXAMPLE SITE', 'links': {'doNo': 'DO-EX-0001'}, 'vehicle': {'plate': 'WXY 1234'}}, actor)
    d2 = dl.save({'id': d['id'], 'updatedAt': d['updatedAt'], 'stepNotes': {'pod': 'Signed by the site clerk'}}, actor)
    check('who and when are kept with the note', d2['stepNotes']['pod'].get('by') == 'Tester' and d2['stepNotes']['pod'].get('at'), d2['stepNotes'])
    check('the history names the note', d2['history'][-1]['what'] == 'Note — Signed DO / POD', d2['history'][-1])
    check('a note leaves the rest of the delivery as it was', d2['from'] == 'EXAMPLE TOWN' and d2['vehicle']['plate'] == 'WXY 1234')
    # a photo (or a colleague) changed the delivery a moment ago: a note still saves; other fields still wait for the latest
    d3 = dl.save({'id': d['id'], 'updatedAt': d['updatedAt'], 'stepNotes': {'arrival': 'Waited at gate 2'}}, actor)
    check('notes do not wait for the latest version', d3['stepNotes']['arrival']['text'] == 'Waited at gate 2' and d3['stepNotes']['pod']['text'] == 'Signed by the site clerk')
    try:
        dl.save({'id': d['id'], 'updatedAt': d['updatedAt'], 'from': 'ELSEWHERE'}, actor)
        check('a stale save of the delivery itself is still refused', False)
    except Exception as e:   # noqa: BLE001
        check('a stale save of the delivery itself is still refused', 'changed' in str(e).lower(), e)
    d4 = dl.save({'id': d['id'], 'updatedAt': d3['updatedAt'], 'stepNotes': {'pod': 'Signed by the site clerk'}}, actor)
    check('the same text again: who / when unchanged', d4['stepNotes']['pod']['at'] == d3['stepNotes']['pod']['at'])
    found = [x for x in dl.find_for_refs('DO-EX-0001') if x['id'] == d['id']]
    check('AI Verification gets the notes with the delivery', found and found[0].get('stepNotes', {}).get('Signed DO / POD') == 'Signed by the site clerk', found[:1])
    check('the list counts the notes', [x for x in dl.list_deliveries() if x['id'] == d['id']][0].get('notes') == 2)
    dl.delete(d['id'], actor)

# ── the page ───────────────────────────────────────────────────────────────────────────────────────────────────
dj, dc = read('web/deliveries.js'), read('web/deliveries.css')
check('each step: "Add a note", then a note box with who / when', 'data-note-add=' in dj and 'data-note=' in dj and 'function noteMeta' in dj)
check('saves itself after a pause or when leaving the box; one save at a time', 'queueNote(k,1200)' in dj and "addEventListener('focusout'" in dj and 'noteChain=noteChain.then' in dj)
check('Save, Back and closing the tab take the notes along', 'await flushNotes()' in dj and 'body.stepNotes' in dj and 'Object.keys(state.noteDraft).length' in dj)
check('a note being typed survives a photo arriving (draft kept, focus kept)', 'state.noteDraft[k]!=null' in dj and 'focusNote' in dj)
check('a note does not count as an unsaved change of the form', "!(e.target.dataset&&e.target.dataset.note))state.dirty=true" in dj)
check('the notes are in the report, the summary and the photo viewer', '<p class="note">' in dj and "out.push('Notes:')" in dj and 'dl-v-note' in dj)
check('the list shows how many notes', 'dl-mini note' in dj)
check('AI Verification shows the notes beside the delivery', 'Notes on the photos' in read('web/invoice_verification.js'))
check('phone: 16 px in the note box (no zoom on iPhone)', '.dl-step-note textarea{font-size:16px}' in dc)
check('fresh files', re.search(r"const V='1C(6[2-9]|[7-9]\d)[a-z]?'", read('web/delivery_view.js')) and re.search(r'delivery_view\.js\?v=1C(6[2-9]|[7-9]\d)[a-z]?', read('web/index.html'))
      and re.search(r'invoice_verification\.js\?v=1C(6[2-9]|[7-9]\d)[a-z]?', read('web/invoice_verification.html')))
check('English only', not re.search(r'[一-鿿]', dj))

print('V1C62 TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
