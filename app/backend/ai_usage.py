"""1C86 · what each AI call costs: the tokens the service reports, by purpose and model.

Only written when BM_AI_USAGE_LOG names a file (one JSON line per call) — used to measure the cost of an invoice,
a quotation or a packing list. Never stores the page, the prompt or the answer."""
import json
import os
import sys
import threading
import time

_LOCK = threading.Lock()


def _purpose():
    for depth in range(2, 9):
        try:
            name = sys._getframe(depth).f_globals.get('__name__', '')
        except ValueError:
            break
        if name not in ('ai_usage', 'ai_agent', '__main__') and not name.startswith(('requests', 'urllib')):
            return name
    return 'unknown'


def note(model, usage, purpose=None):
    path = os.environ.get('BM_AI_USAGE_LOG')
    if not path or not isinstance(usage, dict):
        return
    row = {'at': round(time.time(), 1), 'purpose': purpose or _purpose(), 'model': model,
           'input': int(usage.get('input_tokens') or 0), 'cacheRead': int(usage.get('cache_read_input_tokens') or 0),
           'cacheWrite': int(usage.get('cache_creation_input_tokens') or 0), 'output': int(usage.get('output_tokens') or 0)}
    try:
        with _LOCK, open(path, 'a', encoding='utf-8') as fh:
            fh.write(json.dumps(row) + '\n')
    except OSError:
        pass
