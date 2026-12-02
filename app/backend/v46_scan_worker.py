"""One-page OCR worker. Called as a child process with a hard wall-time limit."""
import json, sys
from pathlib import Path
from invoice_scanner import scan_pdf
source_path = Path(sys.argv[1]); page = int(sys.argv[2])
try:
    result = scan_pdf(source_path.read_bytes(), str(page), ocr=True)
    print(json.dumps(result, ensure_ascii=False, default=str))
except Exception as error:
    print(json.dumps({'scanAudit': {'successfulPages': 0, 'failedPages': 1,
         'feeCandidates': 0, 'unverifiedAmounts': 0}, 'invoices': [],
         'pageErrors': [{'page': page, 'error': type(error).__name__ + ': ' + str(error)[:200]}]}, ensure_ascii=False))
