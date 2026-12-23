"""One-page OCR worker. Called as a child process with a hard wall-time limit."""
import time
_began = time.time()
import json, os, sys
from pathlib import Path
from invoice_scanner import scan_pdf
_ready = time.time()
source_path = Path(sys.argv[1]); page = int(sys.argv[2])
try:
    result = scan_pdf(source_path.read_bytes(), str(page), ocr=True)
    # 1D11: where the time of a page goes: [seconds to start this program, seconds of each question to Claude, seconds in all]
    try:
        import ai_page_reader
        asked = float(os.environ.get('BM_ASKED_AT') or _began)
        result['took'] = {'start': round(_ready - asked, 1), 'ai': list(ai_page_reader.TOOK), 'all': round(time.time() - asked, 1)}
    except Exception:  # noqa: BLE001
        pass
    print(json.dumps(result, ensure_ascii=False, default=str))
except Exception as error:
    print(json.dumps({'scanAudit': {'successfulPages': 0, 'failedPages': 1,
         'feeCandidates': 0, 'unverifiedAmounts': 0}, 'invoices': [],
         'pageErrors': [{'page': page, 'error': type(error).__name__ + ': ' + str(error)[:200]}]}, ensure_ascii=False))
