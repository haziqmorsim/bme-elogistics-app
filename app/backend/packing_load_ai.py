"""1C82 · Claude checks how a packing list is loaded onto lorries (packing_lorry.js works the load plan out itself).

The browser sends the packages (size, weight, packing, what is inside, the stacking rule it gave each one) and the
lorries it filled (type, what decides it — floor or weight —, axle loads, what is on it, what is left). Claude answers:
  · handling: for packages whose stacking rule is wrong — fragile goods (tubes, glass, instruments, panels) never carry
    or ride on others, soft goods (insulation) may ride on top but carry nothing, strong crates may carry — each named
    by its package number with one short reason
  · tips: at most 6 concrete things a load planner would do — which package to move to which lorry to save one, what
    to load first, which load needs a permit, crane or forklift, lashing of tall or narrow stacks — each naming the lorry
    numbers and packages
Claude may only name packages and lorries that exist; anything else is dropped. Nothing is saved.
Only with a Claude key (ANTHROPIC_API_KEY). BM_AI_PACK_LOAD=0 turns it off.
"""
import json
import os
import re
import time

TIME_LIMIT = 55
MAX_PACKAGES = 220
MAX_LORRIES = 40
RULES = ('stack', 'top', 'alone')

PROMPT = """LORRY-LOAD-REVIEW
You are an experienced load planner for BoilerMech (Malaysian boiler maker). A DRAFT packing list is being planned onto
lorries from the factory. The plan above was worked out by arithmetic from the outer size and weight of every package,
the plate of every lorry type (BDM gross, BTM unladen, each axle limit BG1, BG2 …) and a stacking rule per package:
  stack = may carry another package and may ride on one; top = may ride on a stronger package but carries nothing;
  alone = neither (fragile or dangerous).
Typical mistakes people make: 7 lorries where 5 would do, because some lorries are full by length but light, others
heavy but short; fragile tubes or panels under other cargo; heavy loads over the front of a trailer (drive axle over).

Return ONLY one JSON object, no other text:
{"summary": "2 sentences at most: how good the plan is and the most useful change",
 "handling": [{"id": "package no.", "rule": "stack" | "top" | "alone", "why": "one sentence, 18 words at most"}],
 "tips": [{"text": "one sentence, 35 words at most", "lorries": [lorry numbers], "packages": ["package no."]}]}
Rules:
- handling: ONLY packages whose rule given is wrong for what they are. Boiler tubes, thin-wall pipes, glass, sight
  glasses, instruments, gauges, control or electrical panels, electronics → alone. Insulation, ceramic fibre, gaskets,
  cladding sheet → top. A strong timber crate or pallet of steel parts, bricks or bagged cement → stack. A single machine
  crated on its own → top. Paint, chemicals, gas cylinders → alone. When unsure, leave it out.
- tips: 0 to 6, the most useful first. Concrete: name lorries by their number and packages by their number. Say when a
  load is wider than 2.5 m (permit), higher than 4.0 m above the road (route check), or a single piece is heavy enough to
  need a crane. Never repeat what the plan already says. No general advice."""


class LoadAIError(ValueError):
    pass


def enabled():
    try:
        import ai_agent
    except Exception:
        return False
    return os.environ.get('BM_AI_PACK_LOAD', '1') != '0' and ai_agent.configured() and ai_agent.provider() == 'claude'


def _s(v, n):
    if isinstance(v, (dict, list, tuple, set)) or v is None:
        return ''
    return ' '.join(str(v).split())[:n]


def _f(v):
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
        return x if x == x and abs(x) < 1e8 else None
    except (TypeError, ValueError):
        return None


def clean(body):
    if not isinstance(body, dict):
        raise LoadAIError('Nothing to check')
    lst = lambda v: v if isinstance(v, list) else []
    pk, ids = [], set()
    for p in lst(body.get('packages'))[:MAX_PACKAGES]:
        if not isinstance(p, dict):
            continue
        pid = _s(p.get('id'), 40)
        if not pid or pid in ids:
            continue
        ids.add(pid)
        dims = [_f(x) for x in lst(p.get('dims'))[:3]]
        pk.append({'id': pid, 'n': max(1, min(500, int(_f(p.get('n')) or 1))), 'type': _s(p.get('type'), 14), 'sec': _s(p.get('sec'), 40),
                   'desc': _s(p.get('desc'), 80), 'dims': [round(x, 2) for x in dims] if len(dims) == 3 and all(dims) else None,
                   'kg': round(_f(p.get('kg')) or 0), 'rule': _s(p.get('rule'), 6) if _s(p.get('rule'), 6) in RULES else '',
                   'items': [_s(i, 60) for i in lst(p.get('items'))[:5] if isinstance(i, str) and _s(i, 60)]})
    if not pk:
        raise LoadAIError('The list has no packages to load')
    lorries, nos = [], set()
    for l in lst(body.get('lorries'))[:MAX_LORRIES]:
        if not isinstance(l, dict):
            continue
        no = int(_f(l.get('no')) or 0)
        if no <= 0 or no in nos:
            continue
        nos.add(no)
        lorries.append({'no': no, 'type': _s(l.get('type'), 40), 'kg': round(_f(l.get('kg')) or 0), 'payMax': round(_f(l.get('payMax')) or 0),
                        'floor': _s(l.get('floor'), 8), 'len': _s(l.get('len'), 8), 'decides': _s(l.get('decides'), 8),
                        'axles': _s(l.get('axles'), 160), 'packages': [_s(x, 40) for x in lst(l.get('packages'))[:80] if _s(x, 40)]})
    left = [{'id': _s(x.get('id'), 40), 'why': _s(x.get('why'), 120)} for x in lst(body.get('left'))[:40] if isinstance(x, dict) and _s(x.get('id'), 40)]
    return {'label': _s(body.get('label'), 80), 'packages': pk, 'ids': ids, 'lorries': lorries, 'nos': nos, 'left': left,
            'bound': _s(body.get('bound'), 200), 'fleet': _s(body.get('fleet'), 600)}


def _text(c):
    out = ['Packing list: ' + (c['label'] or '(draft)'), 'LORRY TYPES: ' + (c['fleet'] or '?'), '',
           'PACKAGES (no. | how many | packing | section | contents | L x W x H m | kg each | stacking rule given):']
    for p in c['packages']:
        d = ' x '.join('%.2f' % x for x in p['dims']) if p['dims'] else '?'
        out.append(' | '.join([p['id'], str(p['n']), p['type'] or '?', p['sec'] or '?', (p['desc'] + ('; ' + '; '.join(p['items']) if p['items'] else '')) or '?',
                               d, str(p['kg']), p['rule'] or '?']))
    out += ['', 'LORRIES PLANNED (no. | type | kg on it / most it carries | floor used | deck length used | what decides it | axle loads | packages):']
    for l in c['lorries']:
        out.append(' | '.join([str(l['no']), l['type'], '%d / %d' % (l['kg'], l['payMax']), l['floor'], l['len'], l['decides'], l['axles'], ', '.join(l['packages'])]))
    if c['left']:
        out += ['', 'NOT LOADED: ' + '; '.join('%s (%s)' % (x['id'], x['why']) for x in c['left'])]
    if c['bound']:
        out += ['', 'LEAST POSSIBLE: ' + c['bound']]
    return '\n'.join(out)


def _base(pid):
    """"G-21 (2/4)" → "G-21": a range is checked as one package"""
    return re.sub(r'\s*\(\d+/\d+\)\s*$', '', pid or '').strip()


def parse(text, c):
    m = re.search(r'\{.*\}', text or '', re.S)
    if not m:
        raise LoadAIError('The AI did not answer with a check')
    try:
        ans = json.loads(m.group(0))
    except ValueError:
        raise LoadAIError('The AI answer could not be read')
    if not isinstance(ans, dict):
        raise LoadAIError('The AI answer could not be read')
    given = {p['id']: p['rule'] for p in c['packages']}
    handling, seen = [], set()
    for h in (ans.get('handling') if isinstance(ans.get('handling'), list) else []):
        if not isinstance(h, dict):
            continue
        pid, rule = _base(_s(h.get('id'), 40)), _s(h.get('rule'), 6).lower()
        if pid in c['ids'] and pid not in seen and rule in RULES and rule != given.get(pid):
            seen.add(pid)
            handling.append({'id': pid, 'rule': rule, 'why': _s(h.get('why'), 160)})
    tips = []
    for t in (ans.get('tips') if isinstance(ans.get('tips'), list) else []):
        if not isinstance(t, dict) or len(tips) >= 6:
            continue
        txt = _s(t.get('text'), 300)
        if not txt:
            continue
        ls = [int(x) for x in (t.get('lorries') if isinstance(t.get('lorries'), list) else []) if isinstance(x, (int, float)) and not isinstance(x, bool) and int(x) in c['nos']]
        ps = [_base(_s(x, 40)) for x in (t.get('packages') if isinstance(t.get('packages'), list) else [])]
        tips.append({'text': txt, 'lorries': sorted(set(ls))[:8], 'packages': [p for p in dict.fromkeys(ps) if p in c['ids']][:12]})
    return {'summary': _s(ans.get('summary'), 400), 'handling': handling, 'tips': tips}


def review(body):
    if not enabled():
        raise LoadAIError('The AI check needs Claude (ANTHROPIC_API_KEY in the .env file)')
    c = clean(body)
    import ai_agent
    req = {'model': ai_agent.model(), 'max_tokens': 4000, 'output_config': {'effort': 'low'},
           'messages': [{'role': 'user', 'content': [{'type': 'text', 'text': _text(c) + '\n\n' + PROMPT}]}]}
    started = time.time()
    res = ai_agent._send(req, started + TIME_LIMIT)
    text = ''.join(b.get('text') or '' for b in res.get('content') or [] if b.get('type') == 'text')
    out = parse(text, c)
    out['seconds'] = round(time.time() - started, 1)
    out['model'] = ai_agent.model()
    return out
