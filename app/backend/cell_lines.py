"""BoilerMech 1D45 · one row of a table that is many: a workbook or a Word file with everything of a quotation in one row of tall cells,

    TYPE OF LORRY      RATE
    35T, 40ft          RM 3,300.00        the lines of one cell stand beside the lines of the next, the empty ones too
    20T, 40ft          RM 1,450.00

    split(cells) -> the row as several rows, line by line, or None when its cells do not go together like that
Each cell is the list of its lines, an empty line as ''. Synthetic examples only."""
import re

_PRICE = re.compile(r'^\W*(?:(?:RM|MYR|USD|SGD)\s*)?\d{1,3}(?:,\d{3})*(?:\.\d{2})?(?:\s*(?:/|per)\s*\w+)?\W*$', re.I)
_SURE = re.compile(r'\d,\d{3}|\d\.\d{2}\b|\b(?:RM|MYR|USD|SGD)\s*\d', re.I)


def split(cells):
    full = [c for c in cells if any(str(x).strip() for x in c)]
    if len(full) < 2:
        return None
    said = lambda c: [k for k, x in enumerate(c) if str(x).strip()]      # noqa: E731
    prices = [c for c in full if len(said(c)) >= 2 and all(_PRICE.match(str(c[k])) for k in said(c)) and any(_SURE.search(str(c[k])) for k in said(c))]
    words = [c for c in full if c not in prices and len(said(c)) >= 2 and any(re.search(r'[A-Za-z]{2}|\d\s*T\b', str(c[k])) for k in said(c))]
    if not prices or not words:
        return None
    at = {k for c in prices for k in said(c)}
    beside = {k for c in words for k in said(c)}
    if len(at & beside) < .8 * len(at) or any(len(said(c)) >= 2 and len([k for k in said(c) if k in at]) < .5 * len(at) and len(c) < max(at) for c in words):
        return None
    tall = max(len(c) for c in full)
    return [[(c[k] if len(c) > 1 and k < len(c) else c[0] if len(c) == 1 and k == 0 else '') for c in cells] for k in range(tall)]
