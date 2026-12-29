"""V1C22: a supplier quote written as a table in an Outlook e-mail. Outlook keeps the table only in the compressed
RTF part (the plain text puts every cell on its own line); the RTF is decompressed and the HTML inside it rebuilt,
so each table row stays one line. Synthetic RTF and the MS-OXRTFCP specification's own sample."""
import os
import struct
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import ole_files  # noqa: E402

P = Q = 0


def check(name, ok, info=''):
    global P, Q
    if ok:
        P += 1
    else:
        Q += 1
        print('FAIL', name, info)


spec = bytes.fromhex('2d0000002b0000004c5a4675f1c5c7a703000a00726370673132354232'
                     '0af32068656c090020627705b06c647d0a800fa0')
check('LZFu decompression (specification sample)', ole_files.rtf_decompress(spec) == b'{\\rtf1\\ansi\\ansicpg1252\\pard hello world}\r\n')
check('broken input gives nothing, not an error', ole_files.rtf_decompress(b'xx') == b'' and ole_files._rtf_to_text(None) == '')


def mela(text):
    raw = text.encode('latin-1')
    return struct.pack('<IIII', len(raw) + 12, len(raw), 0x414c454d, 0) + raw


rows = ''.join(r'{\*\htmltag64 <tr>}{\*\htmltag80 <td>}{\*\htmltag84 <p>}\htmlrtf {\htmlrtf0 %s{\*\htmltag244 </p>}{\*\htmltag84 <p>}(note)'
               r'{\*\htmltag244 </p>}\htmlrtf }\htmlrtf0 {\*\htmltag88 </td>}{\*\htmltag80 <td>}%s{\*\htmltag88 </td>}'
               r'{\*\htmltag80 <td>}%s{\*\htmltag88 </td>}{\*\htmltag72 </tr>}' % r for r in
               [('ITEM', 'PER M3', 'EST CHARGES'), ('Ocean freight', 'RM 100/M3/TON', 'RM100.00'), ('BL FEE', 'RM50/BL', 'RM50.00'),
                ('Haulage', 'RM 300/TRIP', 'RM300.00')])
doc = (r'{\rtf1\ansi\ansicpg1252\fromhtml1 \deff0{\fonttbl{\f0\fswiss Arial;}}{\*\htmltag19 <html>}Dear team,\par '
       r'{\*\htmltag64 <table>}' + rows + r'{\*\htmltag64 </table>}Total RM450.00\par Caf\'e9 \u8211? end}')
text = ole_files._rtf_to_text(mela(doc))
lines = text.split('\n')
check('table row is one line with tab-separated cells', 'Ocean freight (note)\tRM 100/M3/TON\tRM100.00' in lines, lines)
check('paragraphs inside a cell stay in the cell', 'BL FEE (note)\tRM50/BL\tRM50.00' in lines, lines)
check('RTF-only parts skipped, accents and unicode kept', 'Café – end' in text and '\\htmlrtf' not in text, text)
plain = ole_files._rtf_to_text(mela(r'{\rtf1\ansi{\fonttbl{\f0 Arial;}}A\cell B\cell\row C\par}'))
check('plain RTF table: \\cell and \\row', plain.split('\n')[0] == 'A\tB', plain)
html = ole_files._html_to_text('<table><tr><td><p>One</p><p>two</p></td><td>RM 5.00</td></tr></table><p>After</p>')
check('HTML: a cell with two paragraphs is one cell', html.split('\n')[0] == 'One two\tRM 5.00', html)
src = open(os.path.join(ROOT, 'backend/ole_files.py'), encoding='utf-8').read()
check('read_msg uses the RTF body when there is no HTML part', "_rtf_to_text(_prop(ole, at, '1009'), True)" in src)

# the browser reader turns those rows into fees (node)
js = r"""
global.window=global;const fs=require('fs');const R=%r;
for(const f of ['quote_aligner.js','quote_inclusions.js','quote_doc_parser.js'])eval(fs.readFileSync(R+'/web/'+f,'utf8'));
const t=`NO\tITEM\tPER M3\tEST CHARGES BASED ON MIN 1M3
1\tOcean freight (@ Min 1 M3) - PORT X\tRM 200/M3/TON\tRM200.00
2\tBunker Surcharge (VALIDITY: UNTIL END OF MONTH, SUBJECT TO CHANGE)\tRM 40/M3/TON\tRM40.00
3\tBL FEE\tRM60/BL\tRM60.00
4\tTRANSPORTATION CHARGES - NORMAL LORRY (DELIVERY TILL DOOR ONLY, EXCLUDE UNLOADING, EXCLUDE LABOUR)\tRM 700/TRIP\tRM700.00
TOTAL CHARGES (before SST)\tRM1,000.00
TOTAL SST 6%% (APPLY ON ITEM 3&4 ONLY)\tRM45.60`;
const r=BMQuoteDoc.parse(t,{});
console.log(JSON.stringify({lines:r.lines.map(l=>[l.description.slice(0,12),l.rate,l.uom,l.use]),ok:r.check.some(c=>c.ok&&c.printed===1000)}));
""" % ROOT
out = subprocess.run(['node', '-e', js], capture_output=True, text=True, timeout=60)
import json  # noqa: E402
try:
    res = json.loads(out.stdout.strip().splitlines()[-1])
except Exception:
    res = {'lines': [], 'ok': False, 'err': out.stderr[-300:]}
L = res['lines']
check('four fees read from the e-mail table', len(L) == 4, res)
check('RM60/BL (no space) is a price per B/L, not a column header', any(x[0].startswith('BL FEE') and x[1] == 60 and x[2] == 'BL' for x in L), L)
check('per M3/TON is W/M', all(x[2] == 'W/M' for x in L[:2]), L)
check('a scope note in brackets does not untick the fee', all(x[3] for x in L), L)
check('the fees add up to the printed total before SST', res.get('ok'), res)
print(f'V1C22 QUOTE E-MAIL TESTS: {P} passed, {Q} failed')
sys.exit(1 if Q else 0)
