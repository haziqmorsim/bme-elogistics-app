"""1C79 · Claude checks which packages of a draft packing list can go together (packing_combine.js).

The browser works the steps out itself from the list — how full each package is, measured against packages of the same
size and goods on the same list — and checks packer, goods and weight. Claude gets those steps with the packages and:
  · says for each step: do it / check first / skip, and why, in one sentence a packer understands
  · adds ideas the arithmetic cannot see (a dryer that may fit beside a compressor, parts of one machine packed apart),
    each naming exactly which package goes into which, and what to confirm before doing it — 1C83: also several small
    packages into one (three cartons of fittings into a crate), told the size of each item where the list or 3D packing
    gives it. The page checks every idea (room counted or every item laid out at its real size, weight, packer, goods)
    before it offers it.
Claude may only name packages that are on the list; anything else is dropped. Nothing is saved.
Only with a Claude key (ANTHROPIC_API_KEY). BM_AI_PACK_COMBINE=0 turns it off.
"""
import os
import re
import time

TIME_LIMIT = 55
MAX_PACKAGES = 160
MAX_STEPS = 60

PROMPT = """PACKING-COMBINE-REVIEW
You are an experienced export packer for BoilerMech (Malaysian boiler maker) reviewing a DRAFT packing list before the
cargo is crated. Drafts often end with crates and cases that are only partly filled. Fewer packages means less volume,
fewer crates to build and lash, and fewer freight tons.

Below: the single packages of the list (ranges of identical full crates are left out), and the steps already worked out
by arithmetic: "put GUEST into HOST" = unpack GUEST and pack its contents into HOST, so GUEST no longer exists.
Fill % comes from the same goods in a package of the same size elsewhere on the list ("counted") or from weight / size
("estimate").

Return ONLY one JSON object, no other text:
{"summary": "2 sentences at most: what to do first and how much it saves",
 "review": [{"step": "GUEST>HOST", "verdict": "do" | "check" | "skip", "why": "one sentence, 25 words at most"}],
 "ideas": [{"guests": ["package no.", ...], "host": "package no.", "why": "one sentence, 30 words at most",
            "check": "what the packer must confirm first, 15 words at most"}]}
Rules:
- review: one entry for EVERY step given, same "step" text.
  "skip" when the goods should not travel together (dangerous goods with others, paint or chemicals with electrical
  parts, heavy loose parts with fragile ones, parts for different sites) or the weight is doubtful.
  "check" when it is right in principle but a size or the room is not known.
- ideas: 0 to 6 further combinations the arithmetic could not prove, only between packages on the list, only when a
  packer would really do it (an accessory that usually fits beside the main unit, two light cases of the same goods,
  spares that belong to a unit). "guests" is one package, or up to 4 small ones that go into the same host together
  (cartons of the same goods into one crate) — judge the room from the outer sizes and the item sizes given in
  brackets (mm). A package is a guest in one idea only. Never repeat a step. Never suggest putting anything into a drum,
  a bundle, a bare package or a single machine crated on its own unless that crate clearly has room. Never mix
  dangerous goods.
- When CONTAINERS shows a light last container, the summary says which steps or ideas would empty it (name the packages).
- Use package numbers exactly as written. Be concrete: name both packages and the reason. No general advice."""


class CombineError(ValueError):
    pass


def enabled():
    try:
        import ai_agent
    except Exception:
        return False
    return os.environ.get('BM_AI_PACK_COMBINE', '1') != '0' and ai_agent.configured() and ai_agent.provider() == 'claude'


def _s(v, n):
    if isinstance(v, (dict, list, tuple, set)) or v is None:
        return ''
    return ' '.join(str(v).split())[:n]


def _f(v):
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
        return x if x == x and abs(x) < 1e7 else None
    except (TypeError, ValueError):
        return None


def clean(body):
    """{label, packages, steps} as the browser sends it, bounded and typed."""
    if not isinstance(body, dict):
        raise CombineError('Nothing to check')
    pk, ids = [], set()
    lst = lambda v: v if isinstance(v, list) else []
    for p in lst(body.get('packages'))[:MAX_PACKAGES]:
        if not isinstance(p, dict):
            continue
        pid = _s(p.get('id'), 30)
        if not pid or pid in ids:
            continue
        ids.add(pid)
        dims = [_f(x) for x in lst(p.get('dims'))[:3]]
        pk.append({'id': pid, 'type': _s(p.get('type'), 12), 'sec': _s(p.get('sec'), 40), 'packer': _s(p.get('packer'), 30),
                   'dims': [round(x, 2) for x in dims] if len(dims) == 3 and all(dims) else None,
                   'kg': round(_f(p.get('kg')) or 0), 'fill': _s(p.get('fill'), 40),
                   'items': [_s(i, 70) for i in lst(p.get('items'))[:6] if isinstance(i, str) and _s(i, 70)]})
    if len(pk) < 2:
        raise CombineError('The list needs at least two single packages to combine')
    steps = []
    for s in lst(body.get('steps'))[:MAX_STEPS]:
        if not isinstance(s, dict):
            continue
        g, h = _s(s.get('guest'), 30), _s(s.get('host'), 30)
        if g in ids and h in ids and g != h:
            steps.append({'step': g + '>' + h, 'fill': _s(s.get('fill'), 60), 'kg': _s(s.get('kg'), 40), 'how': _s(s.get('how'), 12)})
    return {'label': _s(body.get('label'), 80), 'packages': pk, 'steps': steps, 'ids': ids, 'load': _s(body.get('load'), 700)}


def _text(c):
    lines = ['Packing list: ' + (c['label'] or '(draft)'), '', 'PACKAGES (no. | type | section | packer | L x W x H m | kg | fill | contents):']
    for p in c['packages']:
        d = ' x '.join('%.2f' % x for x in p['dims']) if p['dims'] else '?'
        lines.append(' | '.join([p['id'], p['type'] or '?', p['sec'] or '?', p['packer'] or '?', d, str(p['kg']), p['fill'] or '?',
                                 '; '.join(p['items']) or '?']))
    lines += ['', 'STEPS WORKED OUT (guest>host | host fill before + guest = after | weight after | how the fill is known):']
    lines += [' | '.join([s['step'], s['fill'], s['kg'], s['how']]) for s in c['steps']] or ['(none)']
    if c.get('load'):
        lines += ['', 'CONTAINERS (an estimate from the outer sizes): ' + c['load']]
    return '\n'.join(lines)


def parse(text, c):
    """Claude's answer → {summary, review, ideas} naming only packages and steps that exist."""
    import packing_ai
    if '{' not in (text or ''):
        raise CombineError('The AI did not answer with suggestions')
    ans = packing_ai.read_json(text)      # 1C95: words around the answer, or a second brace after it, no longer spoil it
    if ans is None:
        raise CombineError('The AI answer could not be read')
    want = {s['step'] for s in c['steps']}
    review, seen = [], set()
    for r in (ans.get('review') if isinstance(ans.get('review'), list) else []):
        if not isinstance(r, dict):
            continue
        st = _s(r.get('step'), 64).replace(' ', '')
        v = _s(r.get('verdict'), 8).lower()
        if st in want and st not in seen and v in ('do', 'check', 'skip'):
            seen.add(st)
            review.append({'step': st, 'verdict': v, 'why': _s(r.get('why'), 220)})
    ideas, pairs, guests_used, hosts = [], set(want), set(), set()
    for r in (ans.get('ideas') if isinstance(ans.get('ideas'), list) else []):
        if not isinstance(r, dict) or len(ideas) >= 6:
            continue
        h = _s(r.get('host'), 30)
        named = r.get('guests') if isinstance(r.get('guests'), list) else [r.get('guest')]   # 1C83: several into one
        gs = []
        for g in named[:4]:
            g = _s(g, 30)
            if g in c['ids'] and g != h and g not in gs and g not in guests_used and g not in hosts and g + '>' + h not in pairs:
                gs.append(g)
        if h in c['ids'] and gs and h not in guests_used:
            for g in gs:
                pairs.add(g + '>' + h)
                guests_used.add(g)
            hosts.add(h)
            ideas.append({'guest': gs[0], 'guests': gs, 'host': h, 'why': _s(r.get('why'), 240), 'check': _s(r.get('check'), 140)})
    return {'summary': _s(ans.get('summary'), 400), 'review': review, 'ideas': ideas}


def review(body):
    if not enabled():
        raise CombineError('The AI check needs Claude (ANTHROPIC_API_KEY in the .env file)')
    c = clean(body)
    import ai_agent
    import packing_ai
    prompt = _text(c) + '\n\n' + PROMPT
    first = packing_ai.effort(len(c['packages']) + len(c['steps']))
    # 1C85 (5): the same list and plan checked again gives the answer already paid for (ai_answer_cache)
    import ai_answer_cache as AC
    ck = AC.key('pack_combine', ai_agent.model(), first, prompt)
    kept = AC.get('pack_combine', ck)
    if kept:
        return dict(kept, seconds=0.0, model=ai_agent.model(), cached=True)
    started = time.time()
    out, _ = packing_ai.ask(prompt, lambda t: parse(t, c), first)
    # 1C95: every step gets its answer — the ones left out are asked for on their own, once
    done = {r['step'] for r in out['review']}
    missing = [s for s in c['steps'] if s['step'] not in done]
    if missing and time.time() - started < TIME_LIMIT:
        c2 = dict(c, steps=missing)
        try:
            more, _ = packing_ai.ask(_text(c2) + '\n\n' + PROMPT + '\n- Only the steps above still need a review: answer them all, and leave "ideas" empty.',
                                     lambda t: parse(t, c2), 'low')
            out['review'] += more['review']
        except Exception:  # noqa: BLE001 — what was answered is kept
            pass
    out['seconds'] = round(time.time() - started, 1)
    out['model'] = ai_agent.model()
    if str(out.get('summary') or '').strip():
        AC.put('pack_combine', ck, {k: v for k, v in out.items() if k not in ('seconds', 'model')})
    return out
