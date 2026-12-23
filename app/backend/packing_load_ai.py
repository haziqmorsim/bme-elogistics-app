"""1C82 · Claude checks how a packing list is loaded onto lorries (packing_lorry.js works the load plan out itself).

The browser sends the packages (size, weight, packing, what is inside, the stacking rule it gave each one) and the
lorries it filled (type, what decides it — floor or weight —, axle loads, what is on it, what is left). Claude answers:
  · handling: for packages whose stacking rule is wrong — fragile goods (tubes, glass, instruments, panels) never carry
    or ride on others, soft goods (insulation) may ride on top but carry nothing, strong crates may carry — each named
    by its package number with one short reason
  · tips: at most 6 concrete things a load planner would do — which package to move to which lorry to save one, what
    to load first, which load needs a permit, crane or forklift, lashing of tall or narrow stacks — each naming the lorry
    numbers and packages
  · 1C83: moves (a package to another lorry of the plan) and retypes (a lorry on another of the lorry types) that save a
    lorry or money — the page applies them to the plan and has the planner check them (deck, stacking rules, axles,
    gross weight, fence) before it offers "Use the AI plan"; what does not hold is shown with the reason and not used
  · 1C95: when its changes do not hold, or save nothing, the page tells it why (tried) and it looks once more
  · 1C89: when the whole set does not hold, the page keeps the changes that hold on their own (in the AI's order) and
    has the planner empty a lorry the AI meant to leave out onto the others where its packages fit
Claude may only name packages, lorries and lorry types that exist; anything else is dropped. Nothing is saved.
Only with a Claude key (ANTHROPIC_API_KEY). BM_AI_PACK_LOAD=0 turns it off.
"""
import os
import re
import time

TIME_LIMIT = 55
MAX_PACKAGES = 220
MAX_LORRIES = 40
RULES = ('stack', 'top', 'like', 'alone')

PROMPT = """LORRY-LOAD-REVIEW
You are an experienced load planner for BoilerMech (Malaysian boiler maker). A DRAFT packing list is being planned onto
lorries from the factory. The plan above was worked out by arithmetic from the outer size and weight of every package,
the plate of every lorry type (BDM gross, BTM unladen, each axle limit BG1, BG2 …) and a stacking rule per package:
  stack = may carry another package and may ride on one; top = may ride on a stronger package but carries nothing;
  like = long steel or plate stacked ONLY on its own kind with timber between (tube bundles on tube bundles, two high;
  pipes on pipes, steel sections on sections, plates on plates, three high) — never under or on a crate;
  alone = neither (fragile, dangerous, or an odd-shaped bare piece).
Typical mistakes people make: 7 lorries where 5 would do, because some lorries are full by length but light, others
heavy but short; fragile tubes or panels under other cargo; heavy loads over the front of a trailer (drive axle over).

Return ONLY one JSON object, no other text:
{"summary": "2 sentences at most: how good the plan is and the most useful change",
 "handling": [{"id": "package no.", "rule": "stack" | "top" | "like" | "alone", "why": "one sentence, 18 words at most"}],
 "tips": [{"text": "one sentence, 35 words at most", "lorries": [lorry numbers], "packages": ["package no."]}],
 "moves": [{"package": "package no.", "to": lorry number}],
 "retype": [{"lorry": lorry number, "type": "a lorry type name exactly as in LORRY TYPES"}]}
Rules:
- handling: ONLY packages whose rule given is wrong for what they are. Bundles of boiler tubes, pipes, steel sections
  (I, H, C beams, columns, the boiler structure) and steel plates or casing plates, bare or strapped → like. A single
  loose thin-wall tube, glass, sight glasses, instruments, gauges, control or electrical panels, electronics → alone. A
  drum, vessel, fan, duct, damper, hopper or conveyor trough on its own (not crated) → alone. Go by the packing given:
  "like" is only for bare or strapped steel (packing PACKAGE, BUNDLE or none); anything in a CRATE, CASE, BOX or on a
  PALLET is a crate (stack, or top / alone for soft or fragile contents) whatever is inside. Insulation, ceramic fibre, gaskets,
  cladding sheet → top. A strong timber crate or pallet of steel parts, bricks or bagged cement → stack. A single machine
  crated on its own → top. Paint, chemicals, gas cylinders → alone. A loose, light or odd-shaped piece (a grating, a
  ring segment, a ladder, a small carton) that could slide or blow off an open lorry → alone (it rides on the deck, not
  on top). A plywood case of light goods → top (its lid is weak). When unsure, leave it out.
- The plan already keeps every stack inside the fence, never puts more on a package than its own weight or its lid
  takes (also right under a small heavy package), sets several smaller packages side by side on a big lid, only stacks
  where the deck is full, keeps the weight over the middle of the deck (and within 60 % of either half of a container),
  and straps what rides on top: do not repeat these.
- tips: 0 to 6, the most useful first. Concrete: name lorries by their number and packages by their number. Say when a
  load is wider than 2.5 m (permit), higher than 4.0 m above the road (route check), or a single piece is heavy enough to
  need a crane. Never repeat what the plan already says. No general advice.
- moves and retype: ONLY a change that saves a whole lorry or makes the plan cheaper — a lorry put on a cheaper type, or
  packages moved so that a lorry can go on a cheaper type or be left out (each lorry also costs about a quarter of a
  40ft trip for the driver, the loading bay and the lashing, so fewer lorries usually wins); leave both empty when the
  plan is already the least possible. The planner has already tried hundreds of such changes: look for what it cannot
  see — two half-empty lorries of the same route whose loads fit one deck together, a long light load and a short heavy
  one that share a trailer. To empty a lorry, move every one of its packages to lorries that have
  the room (see "free": deck length and weight left) — a package of several pieces (R-1 TO R-4) moves as a whole. A
  retype names a type from LORRY TYPES exactly. Every change is checked by the planner against the deck, the stacking
  rules, each axle, the gross weight and the fence before it is offered, so propose only what you see the room for.
  When a lorry can be left out but you cannot tell where each of its packages fits, still move all of them to the
  lorries with the most room: the planner keeps the moves that hold, and places the rest of that lorry itself where they
  fit. When the plan already has the LEAST POSSIBLE number of lorries, propose only what makes it cheaper.
  At most 20 moves and 6 retypes."""


AGAIN = """

SECOND LOOK — the planner checked YOUR LAST PROPOSAL (above) by placing every package, and says what did not hold. Use that:
propose other moves or retypes that avoid those reasons (another lorry with the deck and the weight free, fewer packages, a
different type), or leave moves and retype empty when nothing better is left. "handling" and "tips" stay empty this time."""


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
                        'axles': _s(l.get('axles'), 160), 'packages': [_s(x, 40) for x in lst(l.get('packages'))[:80] if _s(x, 40)],
                        'free': _s(l.get('free'), 80), 'stacked': _s(l.get('stacked'), 300)})
    # 1C83: the lorry types the AI may put a lorry on (by name), each with its id for the page
    types, names = [], {}
    for t in lst(body.get('types'))[:30]:
        if isinstance(t, dict) and _s(t.get('id'), 20) and _s(t.get('name'), 60) and _s(t.get('name'), 60).lower() not in names:
            types.append({'id': _s(t.get('id'), 20), 'name': _s(t.get('name'), 60)})
            names[_s(t.get('name'), 60).lower()] = _s(t.get('id'), 20)
    left = [{'id': _s(x.get('id'), 40), 'why': _s(x.get('why'), 120)} for x in lst(body.get('left'))[:40] if isinstance(x, dict) and _s(x.get('id'), 40)]
    return {'label': _s(body.get('label'), 80), 'packages': pk, 'ids': ids, 'lorries': lorries, 'nos': nos, 'left': left,
            'tried': [_s(x, 220) for x in lst(body.get('tried'))[:24] if isinstance(x, str) and _s(x, 220)],      # 1C95
            'bound': _s(body.get('bound'), 200), 'fleet': _s(body.get('fleet'), 600), 'types': types, 'typeIds': names,
            'cost': round(_f(body.get('cost')) or 0) if body.get('rated') else 0}


def _text(c):
    out = ['Packing list: ' + (c['label'] or '(draft)'), 'LORRY TYPES: ' + (c['fleet'] or '?'), '',
           'PACKAGES (no. | how many | packing | section | contents | L x W x H m | kg each | stacking rule given):']
    for p in c['packages']:
        d = ' x '.join('%.2f' % x for x in p['dims']) if p['dims'] else '?'
        out.append(' | '.join([p['id'], str(p['n']), p['type'] or '?', p['sec'] or '?', (p['desc'] + ('; ' + '; '.join(p['items']) if p['items'] else '')) or '?',
                               d, str(p['kg']), p['rule'] or '?']))
    out += ['', 'LORRIES PLANNED (no. | type | kg on it / most it carries | floor used | deck length used | what decides it | free | axle loads | stacked | packages):']
    for l in c['lorries']:
        out.append(' | '.join([str(l['no']), l['type'], '%d / %d' % (l['kg'], l['payMax']), l['floor'], l['len'], l['decides'], l.get('free') or '?', l['axles'],
                               l.get('stacked') or 'nothing stacked', ', '.join(l['packages'])]))
    if c.get('cost'):
        out += ['', 'COST OF THE TRIPS: RM %d' % c['cost']]
    if c['left']:
        out += ['', 'NOT LOADED: ' + '; '.join('%s (%s)' % (x['id'], x['why']) for x in c['left'])]
    if c['bound']:
        out += ['', 'LEAST POSSIBLE: ' + c['bound']]
    if c.get('tried'):
        out += ['', 'YOUR LAST PROPOSAL, AS THE PLANNER FOUND IT:'] + ['- ' + x for x in c['tried']]
    return '\n'.join(out)


def _base(pid):
    """"G-21 (2/4)" → "G-21": a range is checked as one package"""
    return re.sub(r'\s*\(\d+/\d+\)\s*$', '', pid or '').strip()


def parse(text, c):
    import packing_ai
    if '{' not in (text or ''):
        raise LoadAIError('The AI did not answer with a check')
    ans = packing_ai.read_json(text)      # 1C95: words around the answer, or a second brace after it, no longer spoil it
    if ans is None:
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
    # 1C83: the moves and retypes — only packages, lorries and types that exist; one move per package, never to the lorry
    # it is on already; the page checks the result with the planner before anything is offered
    on = {}
    for l in c['lorries']:
        for p in l['packages']:
            on.setdefault(_base(p), set()).add(l['no'])
    moves, moved = [], set()
    for m in (ans.get('moves') if isinstance(ans.get('moves'), list) else []):
        if not isinstance(m, dict) or len(moves) >= 20:
            continue
        pid, to = _base(_s(m.get('package'), 40)), m.get('to')
        if isinstance(to, bool) or not isinstance(to, (int, float)) or int(to) != to:
            continue
        to = int(to)
        if pid in c['ids'] and pid not in moved and to in c['nos'] and on.get(pid) and on[pid] != {to}:
            moved.add(pid)
            moves.append({'package': pid, 'to': to})
    retype, done = [], set()
    for r in (ans.get('retype') if isinstance(ans.get('retype'), list) else []):
        if not isinstance(r, dict) or len(retype) >= 6:
            continue
        no, name = r.get('lorry'), _s(r.get('type'), 60).lower()
        if isinstance(no, bool) or not isinstance(no, (int, float)) or int(no) != no:
            continue
        no = int(no)
        tid = c.get('typeIds', {}).get(name)
        cur = next((l for l in c['lorries'] if l['no'] == no), None)
        if tid and cur and no not in done and cur['type'].lower() != name:
            done.add(no)
            retype.append({'lorry': no, 'type': tid})
    return {'summary': _s(ans.get('summary'), 400), 'handling': handling, 'tips': tips, 'moves': moves, 'retype': retype}


def review(body):
    if not enabled():
        raise LoadAIError('The AI check needs Claude (ANTHROPIC_API_KEY in the .env file)')
    c = clean(body)
    import ai_agent
    import packing_ai
    prompt = _text(c) + '\n\n' + PROMPT + (AGAIN if c['tried'] else '')
    first = 'low' if c['tried'] else packing_ai.effort(len(c['packages']) + 2 * len(c['lorries']))
    # 1C85 (5): the same list and plan checked again gives the answer already paid for (ai_answer_cache)
    import ai_answer_cache as AC
    ck = AC.key('pack_load', ai_agent.model(), first, prompt)
    kept = AC.get('pack_load', ck)
    if kept:
        return dict(kept, seconds=0.0, model=ai_agent.model(), cached=True)
    started = time.time()
    out, _ = packing_ai.ask(prompt, lambda t: parse(t, c), first)
    out['seconds'] = round(time.time() - started, 1)
    out['model'] = ai_agent.model()
    if str(out.get('summary') or '').strip():
        AC.put('pack_load', ck, {k: v for k, v in out.items() if k not in ('seconds', 'model')})
    return out
