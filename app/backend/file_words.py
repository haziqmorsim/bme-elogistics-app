"""1C99 · A file that cannot be opened, said in words a person can act on.

The readers (openpyxl, pdfium, PyMuPDF, Pillow, the .xls reader) each have their own way of refusing a file: "File is not
a zip file", "PdfiumError", "Unsupported file layout" … or an error the page only saw as "unexpected error". There are
three real reasons: the file is empty, damaged (or renamed from something else), or locked with a password."""
import re

EXCEL = 'This Excel file could not be opened: it is damaged, locked with a password, or not really an Excel file. Open it in Excel, save it again as .xlsx without a password, and upload that copy.'
PDF = 'This PDF could not be opened: it is damaged or locked with a password. Open it on your computer, print or save it as a new PDF, and upload that copy.'
PICTURE = 'This picture could not be opened: it is damaged or not really a picture. Take the photo again, or save it as JPG or PNG.'
EMPTY = 'This file is empty (0 bytes). Choose the file again; if it comes from an e-mail or OneDrive, save it to your computer first.'

_TEXT = ((re.compile(r'not a zip file|BadZipFile|bad magic number|\[Content_Types\]|no item named .{0,60} in the archive|Unsupported file layout|zlib|bad CRC|Truncated file header', re.I), EXCEL),
         (re.compile(r'Failed to load document|PDFium|PdfiumError|Failed to open stream|FileDataError|cannot open broken document|No objects found|document closed or encrypted|Data format error|needs? a password', re.I), PDF),
         (re.compile(r'cannot identify image|UnidentifiedImageError|image file is truncated|Truncated File Read|broken data stream', re.I), PICTURE))
_CLASS = {'BadZipFile': EXCEL, 'InvalidFileException': EXCEL, 'OleError': EXCEL, 'LargeZipFile': EXCEL, 'PdfiumError': PDF, 'FileDataError': PDF, 'EmptyFileError': PDF, 'PDFSyntaxError': PDF, 'PdfminerException': PDF,
          'UnidentifiedImageError': PICTURE, 'DecompressionBombError': PICTURE}


def of_text(text):
    """The plain sentence for a technical refusal inside an error text, or ''."""
    for rx, plain in _TEXT:
        if rx.search(str(text or '')):
            return plain
    return ''


def of(exc):
    """The plain sentence for an exception of a file reader, or '' (another kind of error)."""
    seen = 0
    while exc is not None and seen < 5:
        name = type(exc).__name__
        if name in _CLASS:
            return _CLASS[name]
        if name in ('KeyError', 'ValueError', 'error', 'EOFError', 'RuntimeError', 'Error', 'OSError', 'SyntaxError'):
            t = of_text(str(exc))
            if t:
                return t
        exc, seen = exc.__cause__ or exc.__context__, seen + 1
    return ''
