"""Stand-in for the Windows PowerShell OCR worker (tests only): same stdin/stdout protocol, answered by Tesseract."""
import base64
import sys

import pytesseract
from PIL import Image


def emit(s):
    sys.stdout.write(s + '\n')
    sys.stdout.flush()


emit('READY\ten-US')
emit('__END__')
for line in sys.stdin:
    line = line.strip()
    if not line or line == '__quit__':
        break
    try:
        path = base64.b64decode(line).decode('utf-8')
        d = pytesseract.image_to_data(Image.open(path), output_type=pytesseract.Output.DICT)
        n, last = 0, None
        for i, t in enumerate(d['text']):
            if not str(t).strip():
                continue
            key = (d['block_num'][i], d['par_num'][i], d['line_num'][i])
            if key != last:
                n, last = n + 1, key
            emit('W\t%d\t%d\t%d\t%d\t%d\t%s' % (n, d['left'][i], d['top'][i], d['width'][i], d['height'][i], base64.b64encode(str(t).encode('utf-8')).decode('ascii')))
    except Exception as exc:
        emit('E\t' + base64.b64encode(str(exc).encode('utf-8')).decode('ascii'))
    emit('__END__')
