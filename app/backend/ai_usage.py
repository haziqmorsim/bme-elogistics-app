"""1C86 · what each AI call costs: the tokens the service reports, by purpose and model.

Only written when BM_AI_USAGE_LOG names a file (one JSON line per call) — used to measure the cost of an invoice,
a quotation or a packing list. Never stores the page, the prompt or the answer."""
import json
import os
import sys
import threading
import time

_LOCK = threading.Lock()
_SPENT = threading.local()       # 1D35: what the calls of one reading cost together, told under the file

# US$ for a million tokens: read, kept for the next question, taken from there, written (platform.claude.com, December 2026)
PRICES = (('haiku', (.10, .125, .01, .50)), ('sonnet', (2.0, 2.5, .10, 10.0)), ('opus', (4.0, 5.0, .20, 20.0)))


def cost(model, usage):
    """US$ of one call by the tokens the service reports; None for a model whose price is not known here."""
    p = next((v for k, v in PRICES if k in str(model or '')), None)
    if p is None or not isinstance(usage, dict):
        return None
    n = [int(usage.get(k) or 0) for k in ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens', 'output_tokens')]
    if 'haiku' in str(model) and sum(n[:3]) > 100000:
        p = [5 * x for x in p]
    return sum(a * b for a, b in zip(n, p)) / 1e6


def begin():
    _SPENT.calls, _SPENT.usd = 0, 0.0


def spent():
    return {'calls': getattr(_SPENT, 'calls', 0), 'usd': round(getattr(_SPENT, 'usd', 0.0), 4)}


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
    _SPENT.calls = getattr(_SPENT, 'calls', 0) + 1
    _SPENT.usd = getattr(_SPENT, 'usd', 0.0) + (cost(model, usage) or 0)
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
