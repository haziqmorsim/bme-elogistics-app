"""1C95 · one careful call to Claude for the packing list checks (packing_combine_ai.py, packing_load_ai.py).

A list of ordinary size is thought through (effort medium); a very long one is answered fast (low). An answer that takes too
long, is cut off or cannot be read is not asked for again in the same way — it was, three times over — but once more with less
thinking, in the time left. So the person has an answer, or a plain message, within about a minute and a half.
BM_AI_PACK_EFFORT (low / medium / high) fixes the first effort.
"""
import json
import os
import re
import time

FIRST = 50            # seconds for the first answer
SECOND = 38           # and for the shorter one
MAX_TOKENS = 16000    # the thinking of the model counts too


def effort(size):
    """`size`: how much there is to weigh up (packages, steps, lorries)."""
    v = (os.environ.get('BM_AI_PACK_EFFORT') or '').strip().lower()
    if v in ('low', 'medium', 'high'):
        return v
    return 'medium' if size <= 90 else 'low'


def read_json(text):
    """The first whole JSON object of an answer (words before or after it do no harm), or None."""
    dec = json.JSONDecoder()
    for m in re.finditer(r'\{', text or ''):
        try:
            v, _ = dec.raw_decode(text[m.start():])
        except ValueError:
            continue
        if isinstance(v, dict) and v:
            return v
    return None


def ask(prompt, parse, first):
    """parse(text) → the answer, or raises ValueError when it cannot be used. Returns (answer, effort used)."""
    import ai_agent
    efforts = [first] + (['low'] if first != 'low' else ['low'])
    last = None
    for i, eff in enumerate(efforts):
        body = {'model': ai_agent.model(), 'max_tokens': MAX_TOKENS, 'output_config': {'effort': eff},
                'messages': [{'role': 'user', 'content': [{'type': 'text', 'text': prompt}]}]}
        try:
            res = ai_agent._send(body, time.time() + (FIRST if i == 0 else SECOND), quick=True)
        except ai_agent.AIUnavailable as exc:
            if exc.status in (400, 401, 403, 404, 413, 422):      # the key or the request: asking again changes nothing
                raise
            last = exc
            continue
        text = ''.join(b.get('text') or '' for b in res.get('content') or [] if b.get('type') == 'text')
        try:
            return parse(text), eff
        except ValueError as exc:
            last = exc
    raise last
