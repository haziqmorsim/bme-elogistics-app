"""1D39 · files that cannot be read say so before any AI is asked; every page of a TIFF is read; what is looked for is found among the expired
ones too. Synthetic data only, no call leaves this computer."""
import io
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'backend')]
os.environ['BM_AI_ANSWER_CACHE'] = tempfile.mkdtemp()
os.environ['ANTHROPIC_API_KEY'] = 'test-local'
for k in ('BM_AI_MODEL', 'BM_AI_DISABLED', 'BM_AI_QUOTE_READ', 'BOILERMECH_DATABASE_URL', 'BM_AI_API_URL'):
    os.environ.pop(k, None)
import pymupdf                            # noqa: E402
from PIL import Image                     # noqa: E402
import ai_agent                           # noqa: E402
import ai_quote_read as A                 # noqa: E402
import supplier_document_import as S      # noqa: E402

P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:500])


CALLS = []
ai_agent._post = lambda *a, **k: CALLS.append(1) or 1 / 0


def page(text='Ocean Freight 1,250.00'):
    d = pymupdf.open()
    p = d.new_page()
    if text:
        p.insert_text((50, 80), text, fontsize=14)
    return d


good = page()
FILES = {'locked.pdf': (good.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw='a', owner_pw='b'), 'password'), 'broken.pdf': (good.tobytes()[:400], 'damaged'),
         'blank.pdf': (page('').tobytes(), 'empty'), 'named.pdf': (b'hello', 'not a PDF'), 'letter.docx': (b'PK\x03\x04x', 'Word'), 'tool.exe': (b'MZ\x90' + b'\0' * 50, 'Upload the supplier quotation')}
for name, (blob, word) in FILES.items():
    for fn in (A.read_saving, A.read):
        try:
            fn(blob, name)
            said = 'read'
        except ValueError as e:
            said = str(e)
        check('%s: said in plain words by %s' % (name, fn.__name__), word in said, said)
check('… and the AI was asked for none of them', not CALLS, len(CALLS))
for name, blob in (('a.pdf', good.tobytes()), ('a.csv', b'a,b'), ('a.txt', b'x'), ('m.eml', b'From: a@example.com\nSubject: x\n\nhello')):
    check(name + ' may be tried', S.refuse(blob, name) == '', S.refuse(blob, name))

pic = [Image.open(io.BytesIO(page('PAGE %d  Freight 1,2%d0.00' % (k, k))[0].get_pixmap(dpi=120).tobytes('png'))).convert('L') for k in (1, 2, 3)]
b = io.BytesIO()
pic[0].save(b, 'TIFF', save_all=True, append_images=pic[1:], dpi=(120, 120))
T = b.getvalue()
check('a fax of three pages: three pages', len(pymupdf.open(stream=S.tiff_pdf(T), filetype='pdf')) == 3)
blocks = A._blocks_for(T, 'fax.tif')
check('… each a picture the AI can open', [x['source']['media_type'].split('/')[0] for x in blocks if x['type'] == 'image'] == ['image'] * 3 and not any('tif' in x['source']['media_type'] for x in blocks if x['type'] == 'image'), [x['type'] for x in blocks])
doc = S.extract(T, 'fax.tif', store=False, with_pages=True, ai=False)
check('… and read by the system page by page, under its own name', len(doc['pages']) == 3 and doc['source']['name'] == 'fax.tif', (len(doc['pages']), doc['source']))

web = lambda f: open(os.path.join(ROOT, 'web', f), encoding='utf-8').read()      # noqa: E731
check('an expired quotation that is looked for is offered', 'data-qa="showother"' in web('quote_records.js') and "a === 'showother'" in web('quote_records.js') and 'data-lq-showother' in web('lorry_quotes.js') and "has('showother')" in web('lorry_quotes.js'))
print(f'{P} passed, {F} failed')
sys.exit(1 if F else 0)
