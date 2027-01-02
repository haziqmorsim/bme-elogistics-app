"""1C99 · Ask AI answered by the system itself — when Claude is used up, switched off or cannot be reached.

Until now that fallback only knew fee lines. A question about a job, an approval, a work order, a packing list or "how
do I …" got a fee search that found nothing. This module answers those from the same records Claude reads (ai_tools, so
the same permissions and the same figures) and from assistant_guide (how the app works, the words of the trade).

  answer(ctx, question, page, history)   an answer the system is sure of, else None (the fee engine goes on)
  nothing_found(ctx, question, page)     instead of "no matching record": what was found elsewhere, or what to ask

No guessing: every figure comes from a record or from exact arithmetic, and a question that is not understood is said
to be not understood. Answers are Markdown with the same [quote:…] references the chat turns into buttons."""
import datetime
import difflib
import re

import ai_tools
import assistant_guide as guide
import job_numbers
from ai_tools import _date, _norm, _num

ENGINE = 'BoilerMech built-in answers'

# words the questions are made of — a mistyped one is read as the nearest of these (only to understand the question;
# names and numbers are searched as typed)
_VOCAB = ('approve approved approval approver waiting pending manager quotation quotations quotes quote supplier suppliers invoice invoices packing package packages container containers '
          'delivery deliveries delivered lorry lorries work order orders latest newest recent status review reviews reviewed returned rejected combine weight heaviest total '
          'create import upload export password transport request requests signed issued draft cancelled compare cheapest lowest difference between project projects cost costs '
          'spend spent average photos missing yesterday today week month demurrage detention haulage customs incoterm pallets dimension dimensions list lists number history '
          'expired expire expires expiring ending validity what which where when show find search many much').split()
_VOCAB_SET = set(_VOCAB)
_COMMON = set('the and for with from this that have has are was were will would could should please about into then than them they there their your our out not yet all any can does did how who why job jobs fee '
              'fees rate rates price prices port site client customer paid pay make need want tell give open close send sent more most last first next each per over under after before still also only same other '
              'some been being them made page truck trailer cargo crate crates boiler steam drum tube tubes plate factory order orders charge charges between days hours load loading lists explain summarise summarize'.split())


def today():
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)).date()


def tidy(question):
    """Lower case, one space, mistyped question words corrected ("quotaion" → "quotation")."""
    out = []
    for w in re.sub(r'\s+', ' ', str(question or '').lower()).split(' '):
        core = re.sub(r"^[^a-z0-9]+|[^a-z0-9]+$", '', w)
        if len(core) >= 5 and core.isalpha() and core not in _VOCAB_SET and core not in _COMMON and core.rstrip('s') not in _VOCAB_SET:
            near = difflib.get_close_matches(core, _VOCAB, n=1, cutoff=.84)
            if near and near[0][0] == core[0]:
                w = w.replace(core, near[0])
        out.append(w)
    t = ' '.join(out).strip()
    for a, b in ((r'\bwat\b', 'what'), (r'\bpls\b|\bplz\b', 'please'), (r'\bu\b', 'you'), (r'\bw\.?o\.?s?\b(?!\d)', 'work order'), (r'\bquots?\b|\bqtns?\b', 'quotation'),
                 (r'(?<![\w/-])inv\b(?![-/.]\s?\w)', 'invoice'), (r'\bhvnt\b|\bhavent\b', 'have not'), (r"\bwhats\b", 'what is'), (r"\bwho's\b", 'who is')):
        t = re.sub(a, b, t)
    return t


# ── the shape of an answer ───────────────────────────────────────────────────────────────────────
def _out(title, text, objs=(), followups=(), count=0, intent='local', sure=True):
    import ai_agent
    refs = {}
    ai_agent._ref_labels(list(objs), refs)
    used = {r: refs[r] for r in re.findall(r'\[((?:fee|quote|review|packing|wo|trip):[\w-]{1,64})\]', text) if r in refs}
    return {'mode': 'local', 'title': title, 'answer': text, 'refs': used, 'followups': [f for f in followups if f][:3], 'recordCount': count, 'intent': intent,
            'sure': sure, 'engine': ENGINE, 'sources': [], 'warnings': [], 'keyFindings': []}


def rm(v):
    v = _num(v)
    return '—' if v is None else 'RM ' + format(v, ',.2f')


def num(v, d=0):
    v = _num(v)
    return '—' if v is None else format(round(v, d), ',.%df' % d)


def day(v):
    d = _date(v)
    return '%s/%s/%s' % (d[8:10], d[5:7], d[:4]) if d else ''


def when(v):
    """A stored UTC time as the Malaysia day it was."""
    try:
        t = datetime.datetime.fromisoformat(str(v).replace('Z', '+00:00'))
        if t.tzinfo:
            t = t.astimezone(datetime.timezone(datetime.timedelta(hours=8)))
        return t.strftime('%d/%m/%Y')
    except ValueError:
        return day(v)


def cell(v, n=46):
    s = re.sub(r'[|\[\]*_`]+', ' ', str(v or '')).strip()
    s = re.sub(r'\s+', ' ', s)
    return s if len(s) <= n else s[:n - 1].rstrip() + '…'


def table(head, rows):
    align = [(':--' if not h.startswith('>') else '--:') for h in head]
    return '\n'.join(['| ' + ' | '.join(h.lstrip('>') for h in head) + ' |', '|' + '|'.join(align) + '|'] + ['| ' + ' | '.join(str(c) if str(c) else '—' for c in r) + ' |' for r in rows])


def plural(n, one, many=None):
    return '%s %s' % (format(n, ','), one if n == 1 else (many or one + 's'))


NO_ACCESS = 'Your account cannot open %s, so I cannot answer from it. An admin can give access under **User Management → Edit → Module permissions**.'


def _tool(ctx, name, args):
    return job_numbers.tree(ai_tools.BY_NAME[name]['fn'](ctx, args))


# ── 1. hello, thanks ─────────────────────────────────────────────────────────────────────────────
_HELLO = re.compile(r'(?:hi+|hello+|hey+|helo|hai|good (?:morning|afternoon|evening)|salam|assalamualaikum)(?:\s+(?:there|ollie|claude|ai))?[!.? ]*')
_THANKS = re.compile(r'(?:ok(?:ay)?[, ]*)?(?:thanks?(?: you)?|thank you|tq|ty|ok(?:ay)?|k|alright|sure|cool|terima kasih|great|nice|good job|well done|perfect|noted)(?:\s+(?:so much|very much|a lot|ollie|you|claude))*[!.? ]*')
_ABOUT = re.compile(r'(?:help|what (?:can|do) you (?:do|know|help)\b.*|what can i ask.*|who are you|how (?:do|can) i use (?:this|you).*)[!.? ]*')


def _small_talk(ctx, t, page):
    if _HELLO.fullmatch(t):
        return _out('Hello', 'Hello! Ask me about a job, an invoice, a work order, a packing list, a delivery or what we paid for something — or how to do something here.', followups=_ideas(ctx, page), intent='hello')
    if _THANKS.fullmatch(t):
        return _out('You are welcome', 'You are welcome. Anything else?', intent='thanks')
    if re.search(r'\bwhat\b.{0,16}\b(?:can|do|does|is)\b.{0,16}\b(?:this page|on this page|here)\b[?. ]*$|\b(?:explain|about) this page\b', t) and not re.search(r'\b(supplier|fee|cost|cheapest|total|status)\b', t):
        return _out('This page', _abilities(ctx), followups=_ideas(ctx, page), intent='page')   # the chat shows the page's own guide
    if _ABOUT.fullmatch(t):
        return _out('What I can answer', _abilities(ctx), followups=_ideas(ctx, page), intent='help')
    return None


def _abilities(ctx):
    lines = []
    if ctx.can('quotation'):
        lines.append('**Jobs** — which wait for approval, the latest, a job by its number, its suppliers and prices, who approved it')
    if ctx.can('verification'):
        lines.append('**Invoices** — which are open, sent back and why, one invoice against its job')
    if ctx.can('workorder'):
        lines.append('**Work orders** — drafts, issued, not signed yet, one work order by its number')
    if ctx.can('packing'):
        lines.append('**Packing lists** — packages, weight, CBM, the heaviest pieces')
    if ctx.can('delivery'):
        lines.append('**Deliveries** — this week, on the way, photos missing, waiting time')
    if ctx.can('journey'):
        lines.append('**Costs** — a project, a month, a supplier, a fee and its price history')
    lines.append('**How to** do something in the system, **what a charge or a term means**, container sizes, sums and unit conversions')
    return 'I can answer from your own records:\n\n' + '\n'.join('- ' + x for x in lines)


# ── 2. sums and units ────────────────────────────────────────────────────────────────────────────
_UNITS = {'kg': ('kg', 1), 'kgs': ('kg', 1), 'kilo': ('kg', 1), 'kilos': ('kg', 1), 'kilogram': ('kg', 1), 'kilograms': ('kg', 1), 'g': ('kg', .001), 'gram': ('kg', .001), 'grams': ('kg', .001),
          't': ('kg', 1000), 'mt': ('kg', 1000), 'ton': ('kg', 1000), 'tons': ('kg', 1000), 'tonne': ('kg', 1000), 'tonnes': ('kg', 1000), 'lb': ('kg', .45359237), 'lbs': ('kg', .45359237),
          'pound': ('kg', .45359237), 'pounds': ('kg', .45359237),
          'mm': ('m', .001), 'cm': ('m', .01), 'm': ('m', 1), 'meter': ('m', 1), 'meters': ('m', 1), 'metre': ('m', 1), 'metres': ('m', 1), 'km': ('m', 1000), 'mile': ('m', 1609.344), 'miles': ('m', 1609.344),
          'inch': ('m', .0254), 'inches': ('m', .0254), 'in': ('m', .0254), 'ft': ('m', .3048), 'feet': ('m', .3048), 'foot': ('m', .3048),
          'cbm': ('m3', 1), 'm3': ('m3', 1), 'cft': ('m3', .028316846592), 'cuft': ('m3', .028316846592), 'litre': ('m3', .001), 'litres': ('m3', .001), 'liter': ('m3', .001), 'liters': ('m3', .001)}
_UNIT_NAME = {'kgs': 'kg', 'kilo': 'kg', 'kilos': 'kg', 'mt': 'tonnes', 't': 'tonnes', 'ton': 'tonnes', 'tons': 'tonnes', 'tonne': 'tonnes', 'inch': 'inches', 'in': 'inches', 'foot': 'ft', 'feet': 'ft',
              'cuft': 'cft', 'm3': 'CBM', 'cbm': 'CBM', 'mile': 'miles', 'pound': 'lb', 'pounds': 'lb', 'lbs': 'lb', 'meter': 'm', 'meters': 'm', 'metre': 'm', 'metres': 'm'}
_N = r'(\d[\d,]*(?:\.\d+)?|\.\d+)'


def _f(s):
    return float(str(s).replace(',', ''))


def _plain(v, d=4):
    s = format(round(v, d), ',.%df' % d)
    return s.rstrip('0').rstrip('.') if '.' in s else s


def _sums(ctx, t):
    q = re.sub(r'^(?:please |can you |could you )?(?:what is|what\'s|how much is|calculate|compute|work out|convert|calc)\s+', '', t).strip(' ?=.')
    # volume from sizes: 120 x 80 x 100 cm (x 5)
    m = re.fullmatch(r'(?:the )?(?:cbm|volume|m3)?\s*(?:of|for|from)?\s*(?:a |an |one )?(?:package|crate|box|pallet)?\s*(?:of )?%s\s*(mm|cm|m)?\s*[x*]\s*%s\s*(mm|cm|m)?\s*[x*]\s*%s\s*(mm|cm|m)\b\s*(?:[x*]\s*(\d+)\s*(?:pcs|pkgs|packages|crates|boxes|units)?)?(?:\s*(?:to|in|into)\s*(?:cbm|m3))?' % (_N, _N, _N), q)
    if m:
        k = {'mm': .001, 'cm': .01, 'm': 1}[m.group(6)]
        a, b, c = _f(m.group(1)) * k, _f(m.group(3)) * k, _f(m.group(5)) * k
        n = int(m.group(7) or 1)
        one = a * b * c
        return _out('Volume', '**%s CBM**%s\n\n- %s × %s × %s m = %s CBM each%s' % (_plain(one * n, 3), ' for %d packages' % n if n > 1 else '', _plain(a, 3), _plain(b, 3), _plain(c, 3), _plain(one, 4),
                                                                                       '\n- × %d = %s CBM' % (n, _plain(one * n, 3)) if n > 1 else ''), intent='sum')
    # chargeable W/M: 2.3 tonnes and 5 cbm
    if re.search(r'\bw\s*/?\s*m\b|chargeable|revenue ton|freight ton', t):
        w, v = re.search(_N + r'\s*(kgs?|tonnes?|tons?|mt|t)\b', t), re.search(_N + r'\s*(?:cbm|m3)\b', t)
        if w and v:
            tn, cb = _f(w.group(1)) * (.001 if w.group(2).startswith('kg') else 1), _f(v.group(1))
            return _out('W/M', '**%s W/M** — the larger of %s t and %s CBM. LCL is usually charged on this, with a minimum of 1.' % (_plain(max(tn, cb), 3), _plain(tn, 3), _plain(cb, 3)), intent='sum')
    # units
    m = re.fullmatch(_N + r'\s*([a-z]+3?)\s*(?:to|in|into|as|=|is how many|equals?(?: to)?)\s*(?:how many\s*)?([a-z]+3?)', q) or None
    if not m:
        m2 = re.fullmatch(r'how many ([a-z]+3?)\s*(?:is|are|in|for|equals?)\s*(?:there in )?%s\s*([a-z]+3?)' % _N, q)
        m = (m2.group(2), m2.group(3), m2.group(1)) if m2 else None
    else:
        m = m.groups()
    if m and m[1] in _UNITS and m[2] in _UNITS:
        a, b = _UNITS[m[1]], _UNITS[m[2]]
        na, nb = _UNIT_NAME.get(m[1], m[1]), _UNIT_NAME.get(m[2], m[2])
        if a[0] != b[0]:
            kinds = {'kg': 'a weight', 'm': 'a length', 'm3': 'a volume'}
            return _out('Units', '%s is %s and %s is %s — one cannot be turned into the other.%s' % (na, kinds[a[0]], nb, kinds[b[0]],
                        ' For LCL freight, 1 tonne and 1 CBM count the same: the larger of the two is charged (W/M).' if {a[0], b[0]} == {'kg', 'm3'} else ''), intent='sum')
        return _out('Units', '%s %s = **%s %s**' % (_plain(_f(m[0])), na, _plain(_f(m[0]) * a[1] / b[1], 4), nb), intent='sum')
    # 8% of 1,250 · 1250 + 8% · 12.5 * 340
    m = re.fullmatch(r'(?:rm\s*)?%s\s*%%\s*(?:sst\s*)?(?:of|on|from)\s*(?:rm\s*)?%s' % (_N, _N), q)
    if m:
        return _out('Sum', '%s%% of %s = **%s**' % (m.group(1), m.group(2), format(_f(m.group(1)) * _f(m.group(2)) / 100, ',.2f')), intent='sum')
    m = re.fullmatch(r'(?:add|plus|with)\s*%s\s*%%\s*(?:sst\s*)?(?:to|on)\s*(?:rm\s*)?%s' % (_N, _N), q)
    if m:
        q = '%s + %s%%' % (m.group(2), m.group(1))
    e = re.sub(r'\brm\b|(?<=\d),(?=\d{3})', '', q).replace('×', '*').replace('÷', '/').replace('−', '-')
    e = re.sub(r'\b(plus|minus|times|multiplied by|divided by|over)\b', lambda x: {'plus': '+', 'minus': '-', 'times': '*', 'multiplied by': '*', 'divided by': '/', 'over': '/'}[x.group(1)], e)
    e = re.sub(r'(?<=[\d)])\s*x\s*(?=[\d(])', '*', e)
    e = re.sub(r'\s*%\s*sst\b', '%', e)
    if re.fullmatch(r'[\d\s.+\-*/()%]+', e) and re.search(r'\d\s*%?\s*[+\-*/]\s*\(?\s*\.?\d', e) and not re.fullmatch(r'\s*\d{1,4}[-/]\d{1,2}[-/]\d{1,4}\s*|\s*0?[1-9]\d?/(?:0?[1-9]|1[0-2])\s*', e):
        shown = e.strip()
        # "+ 8%" at the end is on top of everything before it, as people write SST
        m = re.fullmatch(r'(.+?)\s*([+\-])\s*(\d+(?:\.\d+)?)\s*%\s*', e)
        if m:
            e = '(%s)*(1%s%s/100)' % (m.group(1), m.group(2), m.group(3))
        e = re.sub(r'(\d+(?:\.\d+)?)\s*%', r'(\1/100)', e)
        r = ai_tools.calculate(ctx, {'expressions': [e]})['results'][0]
        if 'result' in r:
            return _out('Sum', '%s = **%s**' % (cell(shown.replace('*', '×'), 120), _plain(r['result'], 4) if abs(r['result']) < 1 else format(round(r['result'], 2), ',.2f').rstrip('0').rstrip('.')), intent='sum')
        if 'division' in str(r.get('error')):
            return _out('Sum', 'That divides by zero, so there is no result.', intent='sum')
    return None


# ── 3. words of the trade, boxes and lorries ─────────────────────────────────────────────────────
_WHAT = re.compile(r'(?:what (?:is|are|does|do)|what\'s|define|definition of|meaning of|explain(?: to me)?|tell me about|describe)\s+(?:the (?:meaning of |term |word )?|an? )?(.+?)(?:\s+(?:mean|means|stand for|for|used for|charged for|and why.*|in (?:logistics|shipping|freight)))*[?.! ]*')


def _terms(ctx, t):
    m = re.search(r'\b(?:difference|different|compare|versus|vs\.?)\b', t)
    if m:
        parts = re.split(r'\s+(?:and|vs\.?|versus|with|or|from|to)\s+', re.sub(r'.*\b(?:difference between|differences between|compare|different)\b\s*', '', t).strip(' ?.'))
        if len(parts) == 1:
            parts = re.split(r'\s+(?:vs\.?|versus)\s+', t.strip(' ?.'))
        keys = [k for k in (guide.term_key(re.sub(r'^(?:what is |the )+', '', p)) for p in parts[:3]) if k]
        keys = list(dict.fromkeys(keys))
        if len(keys) < 2:                                # "CIF and FOB difference"
            parts = re.split(r'\s+(?:and|vs\.?|versus|or)\s+', re.sub(r'\b(?:what|is|are|the|difference|differences|different|between|of)\b', ' ', t).strip(' ?.,'))
            keys = list(dict.fromkeys(k for k in (guide.term_key(p) for p in parts[:3]) if k))
        if len(keys) >= 2:
            return _out('The difference', '\n\n'.join('**%s**\n%s' % guide.TERMS[k] for k in keys), intent='term')
    m = _WHAT.fullmatch(t) or re.fullmatch(r'(.{2,30}?)\s+(?:meaning|means what|definition|stands for what|is what)[?.! ]*', t)
    k = guide.term_key(m.group(1)) if m else '' if re.search(r'\b(fees?|charges?|costs?|prices?|rates?)\b', t) else guide.term_key(t)
    if not m and k in ('packing list', 'work order'):
        return None                                      # the records are meant
    if ctx.can('journey') and re.search(r'\bfees?\b.{0,30}\b(?:each|every|which) stages?\b|\bstages?\b.{0,24}\bfees?\b.{0,12}\b(?:belong|go)\b', t):
        by = {}
        for c in ai_tools.journey_stages(ctx, {})['feeCodes']:
            by.setdefault(c['stage'] or c['code'][:2], []).append(c['service'])
        if by:
            return _out('Fees by stage', table(['Stage', 'Fees filed there'], [[k, cell('; '.join(dict.fromkeys(v)), 260)] for k, v in sorted(by.items())]), followups=['Which kind of fee costs the most?'], intent='term')
    if re.search(r'\bjourney\b.{0,12}\bstages?\b|\bstages?\b.{0,20}\bjourney\b', t):
        g = ctx.stage_guide() if ctx.can('journey') else {}
        if g:
            return _out('The journey stages', 'A shipment goes through these stages; every fee is filed under one of them:\n\n' + '\n'.join('- **%s** — %s' % (n, cell(v.get('tagline') or v.get('summary'), 160)) for n, v in sorted(g.items())), followups=['Which kind of fee costs the most?'], intent='term')
    if not k and re.fullmatch(r'(?:the |all )?incoterms?(?: 20\d\d)?[?.! ]*', (m.group(1) if m else t).strip()):
        rows = [[guide.TERMS[x][0].split(' — ')[0], cell(guide.TERMS[x][1], 170)] for x in ('exw', 'fca', 'fob', 'cfr', 'cif', 'dap', 'ddp')]
        return _out('Incoterms', 'Who pays for what, and where the risk passes. The ones used most:\n\n' + table(['Term', 'In short'], rows), intent='term')
    if k:
        name, text = guide.TERMS[k]
        more = []
        if ctx.can('journey') and k in ('thc', 'b/l', 'edi', 'smk', 'vgm', 'lss', 'd/o', 'cmc', 'demurrage', 'detention', 'lashing', 'fumigation', 'haulage', 'telex', 'wharfage', 'storage', 'seal'):
            more = ['What did we pay for %s before?' % name.split(' — ')[0], 'Which supplier is cheapest for %s?' % name.split(' — ')[0]]
        return _out(name, '**%s**\n\n%s' % (name, text), followups=more, intent='term')
    return None


def _boxes(ctx, t):
    if re.search(r'\b(?:which|what)\b.{0,12}\b(?:vehicle|lorry|truck)\b.{0,40}\b(?:right|need|use|suitable|best|should|cargo|load)\b|\b(?:lorry|lorries|truck|vehicle)\b.{0,10}\b(?:sizes?|types?|capacity)\b', t) and not re.search(r'\b(?:cost|price|rates?|ordered|job|delivery)\b', t):
        return _out('Which lorry', table(['Lorry', 'Deck', 'Carries about', 'Good for'], guide.LORRIES) + '\n\nThe longest piece decides the deck, then the total weight, then the height (deck + cargo stays under the road limit). With a packing list, **Packing List → Load plan** works it out piece by piece; without one, use **Deliveries → Load planner**. The plate of the real lorry decides.',
                    followups=['What is a low loader?', 'How do I plan the lorries for a packing list?'], intent='box')
    keys = guide.box_keys(t)
    if not re.search(r'\b(size|sizes|dimensions?|measurements?|how (?:big|long|wide|high|tall|many|much)|inside|internal|capacity|payload|cbm|volume|weight|pallets?|fit|fits|hold|holds|load|door|types?|list|difference|vs)\b', t):
        return None
    if re.search(r'\b(cost|price|rate|rates|charge|fee|fees|paid|pay|cheapest|supplier|suppliers|rm|haulage|freight|thc)\b', t):
        return None
    if not keys and re.search(r'\bcontainers?\b.{0,20}\b(sizes?|types?|dimensions?)\b|\b(sizes?|types?|dimensions?)\b.{0,20}\bcontainers?\b', t) and not re.search(r'\b(job|shipment|packing|project|we|our|my|this)\b', t):
        keys = ['20gp', '40gp', '40hc', '20ot', '40ot', '20fr', '40fr']
    if not keys:
        return None
    b = [guide.BOXES[k] for k in keys]
    if re.search(r'\bpallets?\b', t):
        lines = ['- **%s** — about %d pallets of 1.0 × 1.2 m on the floor%s' % (x[0], x[8], ', twice that when they can be stacked' if x[8] else '') for x in b if x[8]]
        if lines:
            return _out('Pallets in a container', '\n'.join(lines) + '\n\nThe weight decides too: not more than about %s t in a %s. For your own packages use **Packing List → Load plan**.' % (_plain(b[0][6]), b[0][0]), intent='box')
    dims = re.search(_N + r'\s*(mm|cm|m)?\s*[x*]\s*%s\s*(mm|cm|m)?\s*[x*]\s*%s\s*(mm|cm|m)\b' % (_N, _N), t)
    if dims:
        k = {'mm': .001, 'cm': .01, 'm': 1}[dims.group(6)]
        L, W, H = (_f(dims.group(i)) * k for i in (1, 3, 5))
        L, W = max(L, W), min(L, W)
        lines = []
        for x in b:
            dw, dh = x[4] or x[2], x[5] or x[3]
            top = 'open top' in x[0] or 'flat rack' in x[0]
            ok = L <= x[1] and W <= (x[2] if top else dw) and (H <= x[3] if top else H <= dh)
            why = '' if ok else ' (%s)' % ', '.join(y for y in ('too long' if L > x[1] else '', 'too wide' if W > (x[2] if top else dw) else '', 'too high for the door' if not top and H > dh else 'higher than the frame — out of gauge' if top and H > x[3] else '') if y)
            lines.append('- **%s** — %s%s' % (x[0], 'fits' if ok else 'does not fit', why))
        return _out('Does it fit?', 'One piece of %s × %s × %s m, standing as given:\n\n%s\n\nLeave a few cm on every side. For a whole shipment use **Packing List → Load plan**.' % (_plain(L), _plain(W), _plain(H), '\n'.join(lines)), intent='box')
    rows = [[x[0], '%.2f × %.2f × %.2f' % x[1:4], '%.2f × %.2f' % (x[4], x[5]) if x[4] else 'no door', _plain(x[7]) if x[7] else '—', _plain(x[6])] for x in b]
    return _out('Container sizes', table(['Container', 'Inside L × W × H (m)', 'Door W × H (m)', '>CBM', '>Payload (t)'], rows)
                + '\n\nUsual figures; the line\'s own container differs by a few cm. On the road the lorry\'s weight limit is often lower than the container\'s payload.', followups=['How many pallets fit in a %s?' % keys[0].upper()], intent='box')


# ── 4. how do I … ────────────────────────────────────────────────────────────────────────────────
def _howto(ctx, t, view):
    ask = bool(guide.ASKS_HOW.search(t)) or bool(guide.COMMAND.search(t))
    if not ask:
        return None
    # "can I see the latest job", "show me how many…" are questions about records
    if re.search(r'\b(how (?:many|much|long|often|old)|latest|last|cheapest|lowest|status of|history of)\b', t) and not re.search(r'\bhow (?:do|to|can|should)\b', t):
        return None
    if guide.COMMAND.search(t) and re.match(r'\s*(?:please\s+)?compare\b', t) and not re.search(r'\bpacking|shipments?|drafts?\b', t):
        return None
    h = guide.howto(t, view)
    if not h:
        return None
    steps = '\n'.join('%d. %s' % (i + 1, s) for i, s in enumerate(h['steps'])) if len(h['steps']) > 1 else h['steps'][0]
    return _out(h['title'], '**%s**\n\n%s' % (h['title'], steps), intent='howto:' + h['key'])


_WRITE = re.compile(r'\b(?:draft|write|compose|prepare|help me (?:write|draft|with))\b.{0,30}\b(?:e-?mail|mail|message|letter|whatsapp|reply|note)\b|\b(?:e-?mail|message|whatsapp|letter)\b.{0,20}\b(?:asking|to ask|template|draft|for (?:a|the) supplier)\b')


def _draft(ctx, t, page):
    if not _WRITE.search(t):
        return None
    facts = page.get('facts') if isinstance(page.get('facts'), dict) else {}
    q = facts.get('openQuotation') if isinstance(facts.get('openQuotation'), dict) else {}
    r = facts.get('openReview') if isinstance(facts.get('openReview'), dict) else {}
    ref = ' '.join(x for x in (_plain_text(q.get('number')), _plain_text(q.get('project'))) if x) or ('Invoice ' + _plain_text(r.get('invoiceRef')) if r.get('invoiceRef') else '[project or job number]')
    what = _plain_text(q.get('project')) and 'project %s' % _plain_text(q.get('project')) or (r.get('invoiceRef') and 'invoice %s' % _plain_text(r.get('invoiceRef'))) or '[shipment]'
    _, _, title, subject, body = next((d for d in guide.DRAFTS if d[1].search(t)), guide.DRAFTS[-1])
    fill = {'ref': ref, 'what': what, 'supplier': _plain_text(r.get('supplier')) or '[supplier]'}
    return _out(title, 'A draft to start from — fill in what is in [brackets]:\n\n**Subject:** %s\n\n%s' % (subject.format(**fill), body.format(**fill)),
                followups=['How do I ask suppliers for their rates?'], intent='draft')


def _plain_text(v):
    return cell(v, 60)


# ── 5. records ───────────────────────────────────────────────────────────────────────────────────
STATUS = {'Preparing': 'Preparing', 'Manager Review': 'With the manager', 'COO Review': 'With the manager', 'Manager Approved': 'Approved — waiting for the invoice', 'Approved': 'Approved & locked',
          'Finalized': 'Approved & locked', 'Rejected': 'Rejected'}
STAGE = {'USER_REVIEW': 'With the user (explain differences)', 'RETURNED_USER': 'Sent back to the user', 'MANAGER_REVIEW': 'With the manager', 'RETURNED_MANAGER': 'With the manager',
         'COO_REVIEW': 'With the manager', 'WITH_COO': 'With the COO', 'COO_APPROVED': 'Approved'}
_JOB_WORD = r'\b(?:jobs?|quotations?|quotes?|comparisons?)\b'
_INV_WORD = r'\b(?:invoices?|invoice reviews?|bills?|verifications?)\b'
_WO_WORD = r'\b(?:work ?-?orders?|purchase orders?)\b'
_PACK_WORD = r'\b(?:packing ?-?lists?|packing|packages?|crates?|shipments?)\b'
_DEL_WORD = r'\b(?:deliver(?:y|ies)|lorr(?:y|ies)\b.{0,24}\b(?:on the way|today|this week|ordered|wait\w*|late|longest)|drivers? (?:late|waiting))\b'
_TRIP_WORD = r'\b(?:trips?|transport requests?|requests?)\b'
_WAIT = r'\b(?:waiting|wait|pending|outstanding|not (?:yet )?approved|to approve|need(?:s|ing)? (?:my |the )?approv\w+|for approval|not (?:been )?approved|unapproved|awaiting|with the manager|manager review|have not (?:been )?approved)\b'
_LATEST = r'\b(?:latest|newest|most recent|last|recent)\b'
_COUNT = r'\bhow many\b|\bnumber of\b|\bcount\b'


def _span(t):
    """(from, to, words) for today / yesterday / this week / last week / a month the question names, else None."""
    d = today()
    if re.search(r'\btoday\b', t):
        return d.isoformat(), d.isoformat(), 'today'
    if re.search(r'\byesterday\b', t):
        y = d - datetime.timedelta(days=1)
        return y.isoformat(), y.isoformat(), 'yesterday'
    if re.search(r'\btomorrow\b', t):
        y = d + datetime.timedelta(days=1)
        return y.isoformat(), y.isoformat(), 'tomorrow'
    m = re.search(r'\b(this|last|next|past)\s+week\b', t)
    if m:
        mon = d - datetime.timedelta(days=d.weekday()) + datetime.timedelta(days={'this': 0, 'last': -7, 'past': -7, 'next': 7}[m.group(1)])
        return mon.isoformat(), (mon + datetime.timedelta(days=6)).isoformat(), '%s week (%s – %s)' % (m.group(1), mon.strftime('%d/%m'), (mon + datetime.timedelta(days=6)).strftime('%d/%m'))
    m = re.search(r'\b(?:last|past)\s+(\d{1,3})\s+days\b', t)
    if m:
        a = d - datetime.timedelta(days=int(m.group(1)))
        return a.isoformat(), d.isoformat(), 'the last %s days' % m.group(1)
    import ai_agent
    p = ai_agent.period(t, d)
    return p


def _job_line(x):
    offers = [s for s in x['suppliers'] if s['pricedLines']]
    low = next((s for s in offers if s['supplier'] == x['lowestCompleteSupplier']), None)
    return [x['quotationNumber'] or '—', cell(x['project'] or x['customer'], 30), cell(' → '.join(y for y in (x['origin'], x['destination']) if y), 44), STATUS.get(x['status'], x['status']),
            rm(low['totalRM']) if low else ('%d priced' % len(offers) if offers else 'no prices yet')]


def _job_table(rows):
    return table(['Job', 'Project', 'Route', 'Status', '>Lowest complete offer'], [_job_line(x) for x in rows]) + '\n\n' + ' '.join('[%s]' % x['ref'] for x in rows[:6])


def _jobs(ctx, t):
    docs = ctx.quotations()
    briefs = [ai_tools._quote_brief(d) for d in docs]
    order = sorted(range(len(docs)), key=lambda i: str(docs[i].get('updatedAt') or docs[i].get('createdAt') or ''), reverse=True)
    rows = [job_numbers.tree(briefs[i]) for i in order]
    return rows, [docs[i] for i in order]


def _job_one(ctx, doc, t):
    """One job in a few lines: where it stands, the offers, who did what."""
    d = job_numbers.tree(ai_tools.get_quotation(ctx, {'id_or_number': str(doc.get('id'))}))
    hist = [h for h in doc.get('decisionHistory') or [] if isinstance(h, dict)]
    head = '**Job %s**%s · %s' % (d['quotationNumber'] or '(no number)', ' · ' + cell(d['project'], 40) if d['project'] else '', STATUS.get(d['status'], d['status']))
    lines = []
    if d['origin'] or d['destination']:
        lines.append('Route: %s' % ' → '.join(cell(x, 50) for x in (d['origin'], d['destination']) if x))
    meta = d.get('meta') or {}
    size = ' · '.join(x for x in ('%s kg' % meta['weight'] if meta.get('weight') else '', '%s CBM' % meta['cbm'] if meta.get('cbm') else '') if x)
    if size:
        lines.append('Cargo: ' + cell(size, 60))
    sent = next((h for h in reversed(hist) if h.get('action') in ('to_manager',)), None)
    appr = next((h for h in reversed(hist) if h.get('action') in ('finalize', 'to_coo', 'finalize_by_invoice')), None)
    back = next((h for h in reversed(hist) if h.get('action') == 'to_preparing'), None)
    if appr and d['status'] in ('Finalized', 'Approved', 'Manager Approved'):
        lines.append('Approved by **%s** on %s%s' % (cell(appr.get('by') or 'a manager'), when(appr.get('at')), ' · supplier: **%s**' % cell(d['selectedSupplier']) if d['selectedSupplier'] else ''))
    elif back and d['status'] == 'Preparing' and (not sent or str(back.get('at')) >= str(sent.get('at'))):
        lines.append('Sent back by **%s** on %s%s' % (cell(back.get('by') or 'the manager'), when(back.get('at')), ': ' + cell(back.get('reason'), 200) if back.get('reason') else ''))
    elif sent and d['status'] in ('Manager Review', 'COO Review'):
        lines.append('Sent to the manager by **%s** on %s — not approved yet' % (cell(sent.get('by') or 'the user'), when(sent.get('at'))))
    elif re.search(r'\bapprov|\breject|\breturn|\bwho\b', t):
        lines.append('It has not been sent for approval yet.')
    text = head + '\n\n' + '\n'.join('- ' + x for x in lines)
    offers = [s for s in d['supplierTotals'] if s['pricedLines']]
    if offers:
        offers.sort(key=lambda s: (s['missingLines'] > 0, s['totalRM']))
        text += ('\n\n' if lines else '') + table(['Supplier', '>Total', 'Lines priced', '>Fees', '>SST'],
                                                  [[cell(s['supplier'], 26), rm(s['totalRM']), '%d%s' % (s['pricedLines'], ' (%d missing)' % s['missingLines'] if s['missingLines'] else ''), rm(s['subtotalRM']), rm(s['sstRM'])] for s in offers[:8]])
        whole = [s for s in offers if not s['missingLines']]
        if len(whole) > 1:
            text += '\n\nLowest complete offer: **%s**, %s below the next.' % (cell(whole[0]['supplier']), rm(whole[1]['totalRM'] - whole[0]['totalRM']))
        elif any(s['missingLines'] for s in offers) and len(offers) > 1:
            text += '\n\nA supplier with missing lines cannot be compared yet: its total is lower only because lines are empty.'
    else:
        text += '\n\nNo supplier has priced lines yet.'
    text += '\n\n[%s]' % d['ref']
    return _out('Job ' + str(d['quotationNumber'] or ''), text, [d], ['Which jobs are waiting for approval?', 'How do I send a job for approval?'], 1, 'job')


def _find_job(ctx, number):
    k = ai_tools._key(job_numbers.stored(number) or number)
    if not k:
        return None
    for d in ctx.quotations():
        if ai_tools._key(d.get('quotationNumber')) == k:
            return d
    m = re.fullmatch(r'[JQ]?0*(\d{1,3})', k)            # "job 5" is J-05
    if m:
        for d in ctx.quotations():
            if re.fullmatch(r'Q0*%s' % m.group(1), ai_tools._key(d.get('quotationNumber')) or ''):
                return d
    for d in ctx.quotations():
        if any(ai_tools._key(x) == k for x in d.get('formerNumbers') or []):
            return d
    return None


_JOB_NO = re.compile(r'(?<![\w/-])(?:job\s*(?:no\.?|number)?\s*)?((?:j|q)\s*-?\s*\d{4,6}-\d{2,3}|(?:j|q)\s*-\s*\d{1,9})(?![\w-])|\bjob\s*(?:no\.?|number|#)?\s*(\d{1,6})\b', re.I)
_WO_NO = re.compile(r'(?<![\w/])wo\s?-?\s?(\d{2})\s?-\s?(\d{3,6})\b', re.I)
_TRIP_NO = re.compile(r'(?<![\w/])t\s?-\s?(\d{3,5})\b', re.I)
_DL_NO = re.compile(r'(?<![\w/])(dl\s?-?\s?[\d-]{2,12})\b', re.I)


def _q_jobs(ctx, t, page, history):
    m = _JOB_NO.search(t)
    if m and not re.search(r'q\d{4}-\d{2}', m.group(0)):
        if not ctx.can('quotation'):
            return _out('Jobs', NO_ACCESS % 'Jobs', intent='access')
        want = (m.group(1) or 'J-' + m.group(2)).replace(' ', '').upper()
        d = _find_job(ctx, want)
        if d is None:
            near = [x for x in (job_numbers.display(y.get('quotationNumber')) for y in ctx.quotations()) if x and difflib.SequenceMatcher(None, str(x), want).ratio() > .8][:4]
            return _out('Job not found', 'There is no job **%s**.%s' % (cell(want), ' Close to it: %s.' % ', '.join(near) if near else ' Check the number in **Jobs**, or ask by project number.'), intent='job')
        return _job_one(ctx, d, t)
    asks = re.search(_JOB_WORD, t)
    waits = re.search(_WAIT, t) and not re.search(_INV_WORD + '|' + _WO_WORD + '|' + _PACK_WORD + '|' + _DEL_WORD, t)
    if not asks and not waits:
        return None
    if re.search(r'\b(fees?|haulage|freight|thc|charges?|history|trend|average)\b', t) and not re.search(_LATEST + '|' + _WAIT + '|' + _COUNT, t):
        return None                                      # a price question that says "quotation": the price history answers
    if not ctx.can('quotation'):
        return _out('Jobs', NO_ACCESS % 'Jobs', intent='access')
    rows, docs = _jobs(ctx, t)
    if not rows:
        return _out('Jobs', 'There are no jobs yet. **Jobs → + Create Job** starts the first one.', intent='jobs')
    span = _span(t)
    if re.search(r'\bwho\b.{0,30}\b(approved?|sent|rejected|returned|created|made|prepared)\b', t) or re.search(r'\b(status|happened|where)\b.{0,40}' + _LATEST, t) or (re.search(_LATEST, t) and not span and not re.search(r'\b(jobs|quotations|quotes)\b', t)):
        pick = 0
        if re.search(r'\bwho\b.{0,20}\b(approved?)\b', t):
            done = [i for i, d in enumerate(docs) if any(h.get('action') in ('finalize', 'to_coo', 'finalize_by_invoice') for h in d.get('decisionHistory') or [] if isinstance(h, dict))]
            if not done:
                return _out('Approvals', 'No job has been approved in the system yet. %s are being prepared.' % plural(sum(1 for r in rows if r['status'] == 'Preparing'), 'job'), followups=['Which jobs are waiting for approval?'], intent='jobs')
            pick = max(done, key=lambda i: max(str(h.get('at') or '') for h in docs[i].get('decisionHistory') or [] if isinstance(h, dict) and h.get('action') in ('finalize', 'to_coo', 'finalize_by_invoice')))
        elif not re.search(r'\bupdated|changed\b', t):
            pick = max(range(len(docs)), key=lambda i: str(docs[i].get('createdAt') or docs[i].get('updatedAt') or ''))
        return _job_one(ctx, docs[pick], t)
    # a list, filtered by what the question says
    want, name = None, 'jobs'
    if re.search(r'\b(preparing|being prepared|draft|not sent|in progress|unfinished)\b', t):
        want, name = ('Preparing',), 'jobs being prepared'
    elif re.search(r'\b(?:waiting for|without|no) (?:the |an? )?invoices?\b', t):
        want, name = ('Manager Approved',), 'jobs approved and waiting for the invoice'
    elif re.search(_WAIT, t):
        want, name = ('Manager Review', 'COO Review'), 'jobs waiting for the manager\'s approval'
    elif re.search(r'\b(sent back|returned|rejected)\b', t):
        want, name = 'back', 'jobs that were sent back'
    elif re.search(r'\b(approved|finali[sz]ed|locked)\b', t):
        want, name = ('Finalized', 'Approved', 'Manager Approved'), 'approved jobs'
    elif re.search(r'\b(not|never) (?:been )?reviewed\b', t):
        want, name = 'review', 'approved jobs without a review'
    left = _leftover(re.sub(r'\b(cheapest|lowest|cheaper|compare|suppliers?|prices?|total|cost|costs|offers?|summar\w+|with|details?|best)\b', ' ', t))
    if not left and re.search(r'\b(?:this|that) (?:job|quotation|quote)\b', t):
        return _out('Which job?', 'Open the job first, or give its number — for example “%s”.' % (rows[0]['quotationNumber'] or 'J-12'), followups=['Show the latest jobs'], intent='jobs')
    if want is None and not re.fullmatch(r'(?:my |the |our )?(?:jobs|quotations|quotes)[?. ]*', t) and not re.search(_LATEST + '|' + _COUNT + r'|\b(list|all|show|open|which|find|search|any)\b', t) and not left and not span:
        return None
    if want is None and left:
        name = 'jobs with “%s”' % ' '.join(left)
    pairs = list(zip(rows, docs))
    if want == 'back':
        pairs = [(r, d) for r, d in pairs if r['status'] == 'Preparing' and [h for h in d.get('decisionHistory') or [] if isinstance(h, dict)] and (d.get('decisionHistory') or [])[-1].get('action') == 'to_preparing']
    elif want == 'review':
        pairs = [(r, d) for r, d in pairs if r['status'] in ('Finalized', 'Approved', 'Manager Approved') and not (d.get('reviews') or (d.get('cooReview') or {}).get('at'))]
    elif want:
        pairs = [(r, d) for r, d in pairs if r['status'] in want]
    if left:
        hit = {x['ref'] for x in _tool(ctx, 'search_quotations', {'query': ' '.join(left), 'limit': 30}).get('quotations', [])}
        pairs = [(r, d) for r, d in pairs if r['ref'] in hit]
    if span:
        pairs = [(r, d) for r, d in pairs if ai_tools._in_range(_date(r['date']) or _date(d.get('createdAt')), span[0], span[1])]
        name += ' · ' + span[2]
    if len(pairs) == 1 and left:
        return _job_one(ctx, pairs[0][1], t)
    if not pairs:
        by = {}
        for r in rows:
            by[STATUS.get(r['status'], r['status'])] = by.get(STATUS.get(r['status'], r['status']), 0) + 1
        return _out('Jobs', 'There are no %s right now.%s' % (name, '\n\nAll jobs: ' + ' · '.join('%s %d' % (k, v) for k, v in by.items()) + '.' if not left else ''), followups=['Show the latest jobs', 'How do I create a job?'], intent='jobs')
    if want is None and not left:
        pairs.sort(key=lambda p: str(p[1].get('createdAt') or p[1].get('updatedAt') or ''), reverse=True)
    show = pairs[:10]
    lead = '**%s**%s' % (plural(len(pairs), 'job'), '' if name == 'jobs' else ' — ' + name)
    if want == ('Manager Review', 'COO Review') or want == 'back':
        lead += '.'
    text = lead + ('' if len(pairs) <= 10 else ', the latest 10:') + '\n\n' + _job_table([r for r, _ in show])
    if want == 'back':
        text += '\n\n' + '\n'.join('- %s: %s' % (r['quotationNumber'], cell((d.get('decisionHistory') or [{}])[-1].get('reason') or 'no reason written', 160)) for r, d in show)
    return _out('Jobs', text, [r for r, _ in show], ['Show the job %s' % show[0][0]['quotationNumber'] if show[0][0]['quotationNumber'] else '', 'Which jobs are waiting for approval?' if want != ('Manager Review', 'COO Review') else 'Show the latest jobs'], len(pairs), 'jobs')


_STOP = set(('a an as the of for to in on at by with from and or is are was were be been do does did have has had i me my we our us you your it its this that these those there here all any some every each please '
             'show list find search give tell get see open look up which what who when where why how many much number count latest newest recent last most first yet still now currently current right ones one not no '
             'status about need needs want can could would should new old jobs job quotation quotations quote quotes comparison comparisons invoice invoices bill bills review reviews reviewed verification verifications '
             'work order orders workorder workorders purchase packing list lists package packages crate crates shipment shipments delivery deliveries trip trips transport request requests waiting wait pending outstanding '
             'approved approve approval approver unapproved awaiting manager coo signed unsigned issued issue draft drafts cancelled canceled returned rejected sent back preparing progress finalized finalised locked '
             'without with being similar match matches matching before belong belongs stands figures same such like any other than then also only just really very lah please '
             'week month year today yesterday tomorrow quarter days day missing photos photo way made make created total totals weight cbm volume heaviest biggest largest sum value amount system records record between '
             'going go happened happen lorry lorries late delayed done closed late planned made prepared user know if out so far total’s whats invoice’s jan feb mar apr may jun jul aug sep oct nov dec january february '
             'march april june july august september october november december').split())


def _leftover(t):
    """The words of a question that name something (a project, a place, a supplier) — not the question itself."""
    out = []
    for w in re.findall(r'[a-z0-9][a-z0-9&./\-]*', t):
        w = w.strip('.-/')
        if len(w) > 1 and w not in _STOP and not re.fullmatch(r'20\d\d', w) and not (w.isdigit() and len(w) < 3):
            out.append(w)
    return out[:6]


def _letters(v):
    return re.sub(r'[^a-z0-9]', '', str(v or '').lower())


def _named_invoice(ctx, t):
    """1D21: the number of a checked invoice in the question ("INV-EX-004", "who approved INV-EX-002") — it was read as a project
    number and answered with "not in the records"."""
    if not re.search(r'\d', t) or not ctx.can('verification'):
        return None
    words = [_letters(w) for w in t.split()]
    said = {''.join(words[i:i + n]) for n in (1, 2, 3) for i in range(len(words) - n + 1)}
    said |= {w[7:] for w in said if w.startswith('invoice')}
    hits = []
    for d in ctx.reviews():
        k = _letters(d.get('invoiceRef'))
        if len(k) < 4 or not re.search(r'\d', k) or k not in said:
            continue
        if (k.isdigit() and len(k) < 6 or re.fullmatch(r'[a-z]{2}\d{3,5}', k)) and not re.search(_INV_WORD, t):
            continue                                     # it may as well be an amount, a year or a project number
        hits.append(d)
    if not hits:
        return None
    if len(hits) == 1:
        return _review_one(ctx, hits[0])
    hits.sort(key=lambda d: str(d.get('createdAt') or ''), reverse=True)
    b = [job_numbers.tree(ai_tools._review_brief(d)) for d in hits[:10]]
    return _out('Invoices', '**%s** have that number:\n\n%s\n\n%s' % (plural(len(hits), 'invoice'), table(['Invoice', 'Supplier', 'Job', '>NET', 'Where it is'], [[cell(x['invoiceRef'], 24), cell(x['supplier'], 30), x['quotationNumber'] or '—', rm(x['netRM']), STAGE.get(x['stage'], x['stage'])] for x in b]),
                                                                  ' '.join('[%s]' % x['ref'] for x in b[:6])), b, ['Which invoices are still open?'], len(hits), 'reviews')


_FOR_ME = r'\bfor me\b|\bmy (?:own )?(?:to ?-?dos?|tasks?|approvals?|turn)\b|\bto ?-?do list\b|\bwhat (?:do|should|must) i (?:need to |have to )?(?:do|approve|finish|check)\b'


def _for_me(ctx, t):
    """1D21: "what is waiting for me": the open to-dos of the bell, then what this person has started and not sent yet. It
    answered with the manager's list, whoever asked."""
    if not re.search(_FOR_ME, t) or re.search(r'\bapprov', t) or re.search('|'.join((_WO_WORD, _PACK_WORD, _DEL_WORD, _TRIP_WORD)), t):
        return None
    user = getattr(ctx, 'user', None) or {}
    if not user.get('id'):
        return None
    jobs, invoices = bool(re.search(_JOB_WORD, t)), bool(re.search(_INV_WORD, t))
    both = jobs == invoices
    import workflow_notify
    todo = [x for x in workflow_notify.list_for(user['id'], 80).get('items') or [] if x.get('todo') == 'open']
    parts, objs, seen = [], [], set()
    for kind, module, on, rows, brief in (('verification', 'verification', both or invoices, ctx.reviews, ai_tools._review_brief), ('quotation', 'quotation', both or jobs, ctx.quotations, ai_tools._quote_brief)):
        if not on or not ctx.can(module):
            continue
        by = {str(d.get('id')): d for d in rows()}
        name = 'invoice' if kind == 'verification' else 'job'
        lines = []
        for x in todo:
            d = by.get(str(x.get('refId')))
            if x.get('kind') != kind or not d or d.get('id') in seen:
                continue
            seen.add(d.get('id'))
            b = job_numbers.tree(brief(d))
            objs.append(b)
            what = cell(re.sub(r'^To do:\s*', '', str(x.get('body') or '').split('\n')[0]), 150)
            lines.append('- **%s** · %s — %s [%s]' % (cell(b.get('invoiceRef') or b.get('quotationNumber') or '(no number)', 24), cell(b.get('supplier') or b.get('project'), 30), what, b['ref']))
        if lines:
            parts.append('**%s to act on**\n\n%s' % (plural(len(lines), name), '\n'.join(lines[:10])))
        own = [d for d in by.values() if d.get('id') not in seen and str(d.get('createdByUserId') or '') == str(user['id'])
               and (str(d.get('workflowStage') or 'USER_REVIEW') == 'USER_REVIEW' if kind == 'verification' else str(d.get('status') or 'Preparing') == 'Preparing')]
        if own:
            own.sort(key=lambda d: str(d.get('updatedAt') or d.get('createdAt') or ''), reverse=True)
            b = [job_numbers.tree(brief(d)) for d in own[:8]]
            objs += b
            parts.append('**%s you started and have not sent to the manager yet**\n\n%s' % (plural(len(own), name), '\n'.join('- %s · %s [%s]' % (cell(x.get('invoiceRef') or x.get('quotationNumber') or '(no number)', 24), cell(x.get('supplier') or x.get('project'), 30), x['ref']) for x in b)))
    if not parts:
        return _out('Nothing is waiting for you', 'Nothing is waiting for you right now%s.' % ('' if both else ' among the ' + ('jobs' if jobs else 'invoices')), followups=_ideas(ctx), intent='approvals')
    return _out('Waiting for you', '\n\n'.join(parts), objs, ['Which jobs are waiting for approval?', 'Which invoices are still open?'], len(objs), 'approvals')


def _q_reviews(ctx, t, page, history):
    if not re.search(_INV_WORD, t) or re.search(r'\b(?:jobs?|quotations?)\b.{0,40}\b(?:waiting for|without|no) (?:the |an? )?invoices?\b', t):
        return None
    if re.search(r'\b(cost|spend|spent|paid|pay|total amount|average|cheapest|per km|trend|breakdown)\b', t) and not re.search(_WAIT + r'|\breview', t):
        return None
    why = re.search(r'\b(why|reason)\b', t)
    state = re.search(_WAIT + r'|\b(reviewed|open|unfinished|not done|returned|rejected|sent back|need attention|attention|checked|approved|above|over|higher|more than|differences?)\b', t)
    left = _leftover(re.sub(r'\b(above|over|higher|than|more|quoted|attention|unfinished|checked|difference|differences|reason)\b', ' ', t))
    bare = re.fullmatch(r'(?:my |the |our |all )?(?:invoices|invoice reviews|bills)[?. ]*', t)
    if not (why or state or bare or re.search(_LATEST, t)):
        return None
    if not ctx.can('verification'):
        return _out('Invoices', NO_ACCESS % 'AI Verification', intent='access')
    docs = sorted(ctx.reviews(), key=lambda d: str(d.get('createdAt') or d.get('invoiceDate') or ''), reverse=True)
    if not docs:
        return _out('Invoices', 'No invoice has been checked yet. **AI Verification → + Scan new invoice** starts the first one.', intent='reviews')
    if left:
        hit = {x['ref'] for x in ai_tools.search_invoice_reviews(ctx, {'query': ' '.join(left), 'limit': 30}).get('reviews', [])}
        if not hit:
            return None if not state else _out('Invoices', 'No checked invoice matches “%s”.' % cell(' '.join(left)), followups=['Which invoices are still open?'], intent='reviews')
        docs = [d for d in docs if 'review:%s' % d.get('id') in hit]
    stage = lambda d: str(d.get('workflowStage') or 'USER_REVIEW')
    if re.search(r'\b(returned|rejected|sent back)\b', t):
        pick, name = [d for d in docs if stage(d).startswith('RETURNED')], 'sent back to the user'
    elif re.search(r'\bapproved\b', t) and not re.search(_WAIT, t):
        pick, name = [d for d in docs if stage(d) == 'COO_APPROVED'], 'approved'
    elif re.search(r'\bcoo\b', t):
        pick, name = [d for d in docs if stage(d) == 'WITH_COO'], 'waiting for the COO'
    elif re.search(_WAIT, t):
        pick, name = [d for d in docs if stage(d) in ('COO_REVIEW', 'MANAGER_REVIEW', 'RETURNED_MANAGER', 'WITH_COO')], 'waiting for approval'
    elif re.search(_LATEST, t) and not state:
        pick, name = docs[:1], 'latest'
    elif why and len(docs) == 1:
        pick, name = docs, ''
    else:
        pick, name = [d for d in docs if stage(d) != 'COO_APPROVED'], 'still open'
    if not pick:
        n = sum(1 for d in docs if stage(d) != 'COO_APPROVED')
        return _out('Invoices', 'No invoice is %s right now.%s' % (name, ' %s still open.' % ('One is' if n == 1 else '%d are' % n) if n and name != 'still open' else ''), followups=['Which invoices are still open?', 'How do I check a new invoice?'], intent='reviews')
    if why or (len(pick) == 1 and (re.search(_LATEST, t) or left)):
        return _review_one(ctx, pick[0])
    b = [job_numbers.tree(ai_tools._review_brief(d)) for d in pick[:10]]
    rows = [[cell(x['invoiceRef'], 24), cell(x['supplier'], 30), x['quotationNumber'] or '—', rm(x['netRM']), STAGE.get(x['stage'], x['stage']), x['linesNeedingAttention'] or '—'] for x in b]
    return _out('Invoices', '**%s** %s%s\n\n%s\n\n%s' % (plural(len(pick), 'invoice'), name, '' if len(pick) <= 10 else ', the latest 10:', table(['Invoice', 'Supplier', 'Job', '>NET', 'Where it is', '>Lines to look at'], rows),
                                                            ' '.join('[%s]' % x['ref'] for x in b[:6])), b, ['Why was an invoice sent back?', 'How do I check a new invoice?'], len(pick), 'reviews')


def _review_one(ctx, doc):
    d = job_numbers.tree(ai_tools.get_invoice_review(ctx, {'id_or_invoice_ref': str(doc.get('id'))}))
    hist = [h for h in (doc.get('workflowHistory') or doc.get('events') or []) if isinstance(h, dict)]
    text = '**Invoice %s** · %s · %s\n\n- %s, NET %s' % (cell(d['invoiceRef']) or '(no number)', cell(d['supplier']), STAGE.get(d['stage'], d['stage']), plural(d['lines'] if isinstance(d['lines'], int) else len(d['lines']), 'fee line'), rm(d['netRM']))
    if d.get('quotationNumber'):
        text += ', checked against job %s' % d['quotationNumber']
    # 1D21: who prepared it, who approved it ("who approved INV-…")
    if doc.get('createdBy'):
        text += '\n- Prepared by **%s** on %s' % (cell(doc['createdBy']), when(doc.get('createdAt')))
    if str(d['stage']) in ('WITH_COO', 'COO_APPROVED') and doc.get('cooApprovedBy'):
        text += '\n- Approved by **%s** on %s' % (cell(doc['cooApprovedBy']), when(doc.get('cooApprovedAt')))
    if str(d['stage']) == 'COO_APPROVED' and doc.get('finalApprovedBy'):      # 1D85: then the COO
        text += '\n- Approved by the COO, **%s**, on %s' % (cell(doc['finalApprovedBy']), when(doc.get('finalApprovedAt')))
    back = next((h for h in reversed(hist + [e for e in doc.get('events') or [] if isinstance(e, dict)]) if 'RETURN' in str(h.get('action') or '').upper() or str(h.get('to') or '').startswith('RETURNED')), None)
    if back and str(d['stage']).startswith('RETURNED'):
        text += '\n- Sent back by **%s** on %s: %s' % (cell(back.get('by') or 'the manager'), when(back.get('at')), cell(back.get('reason') or 'no reason written', 300))
    bad = [l for l in d['lines'] if l.get('openFlags')] if isinstance(d['lines'], list) else []
    if bad:
        text += '\n\n%s%s\n\n' % (plural(len(bad), 'line'), ' differed from the job — the reason that was given:' if str(d['stage']) in ('WITH_COO', 'COO_APPROVED') else ' to look at:') + table(['Fee', '>NET', 'Reason given'], [[cell(l.get('fee'), 50), rm(l.get('netRM')), cell(l.get('reason'), 80) or 'needed'] for l in bad[:10]])
    elif not str(d['stage']).startswith('RETURNED'):
        text += '\n- No line needs attention'
    return _out('Invoice ' + str(d['invoiceRef']), text + '\n\n[%s]' % d['ref'], [d], ['Which invoices are still open?'], 1, 'review')


def _q_workorders(ctx, t, page, history):
    m = _WO_NO.search(t)
    if not m and not re.search(_WO_WORD, t) and not (re.search(r'\bhow much\b.{0,16}\bissued?\b', t) and not re.search(_INV_WORD, t)):
        return None
    if not ctx.can('workorder'):
        return _out('Work orders', NO_ACCESS % 'Work Orders', intent='access')
    orders = ctx.work_orders()
    if m:
        d = _tool(ctx, 'get_work_order', {'id_or_number': 'WO%s-%s' % m.groups()})
        if d.get('error'):
            return _out('Work order not found', 'There is no work order **WO%s-%s**.' % m.groups(), followups=['Show the latest work orders'], intent='workorder')
        return _wo_one(d)
    if not orders:
        return _out('Work orders', 'There are no work orders yet. One is made by itself when a job is approved, or use **Work Orders → Blank work order**.', followups=['How do I make a work order from a job?'], intent='workorders')
    span = _span(t)
    pick, name = list(orders), 'work orders'
    if re.search(r'\b(not|never|un|without|no)\b.{0,16}\bsign\w*|\bunsigned\b|\bto sign\b|\bwaiting for signature\b', t):
        pick, name = [o for o in pick if o.get('status') == 'Issued' and not o.get('signed')], 'issued without a signed copy'
    elif re.search(r'\bsigned\b', t):
        pick, name = [o for o in pick if o.get('signed')], 'signed'
    elif re.search(r'\bdrafts?\b|\bnot issued\b|' + _WAIT, t):
        pick, name = [o for o in pick if o.get('status') == 'Draft'], 'drafts'
    elif re.search(r'\bcancel\w*\b', t):
        pick, name = [o for o in pick if o.get('status') == 'Cancelled'], 'cancelled'
    elif re.search(r'\bissued?\b', t):
        pick, name = [o for o in pick if o.get('status') == 'Issued'], 'issued'
    left = _leftover(t)
    if left:
        hit = {x['ref'] for x in ai_tools.search_work_orders(ctx, {'query': ' '.join(left), 'limit': 30}).get('workOrders', [])}
        pick = [o for o in pick if 'wo:%s' % o.get('id') in hit]
        name += ' with “%s”' % cell(' '.join(left))
    if span:
        pick = [o for o in pick if ai_tools._in_range(_date(o.get('poDate')) or _date(o.get('createdAt')), span[0], span[1])]
        name += ' · ' + span[2]
    if not pick:
        return _out('Work orders', 'No work orders found: %s.' % name, followups=['Show the latest work orders', 'How do I make a work order?'], intent='workorders')
    pick.sort(key=lambda o: str(o.get('poDate') or o.get('updatedAt') or ''), reverse=True)
    if (re.search(_LATEST, t) and not re.search(r'\borders\b', t)) or (len(pick) == 1 and left):
        return _wo_one(_tool(ctx, 'get_work_order', {'id_or_number': str(pick[0].get('id'))}))
    b = [job_numbers.tree(ai_tools._wo_brief(o)) for o in pick[:10]]
    total = sum(_num(o.get('total')) or 0 for o in pick if str(o.get('currency') or 'MYR') == 'MYR' and o.get('status') != 'Cancelled')
    text = '**%s**%s · %s in all\n\n' % (plural(len(pick), 'work order'), '' if name == 'work orders' else ' — ' + name, rm(total)) + table(['Work order', 'Supplier', 'Projects', 'Status', '>Total'],
        [[x['woNo'] + (' R%s' % x['revision'] if x['revision'] else ''), cell(x['supplier'], 32), cell(', '.join(x['projects']), 24), x['status'] + (' · signed' if x['signedCopy'] else ''), rm(x['total'])] for x in b])
    return _out('Work orders', text + '\n\n' + ' '.join('[%s]' % x['ref'] for x in b[:6]), b, ['Which work orders are not signed yet?', 'How do I send a work order to the supplier?'], len(pick), 'workorders')


def _wo_one(d):
    if d.get('error'):
        return _out('Work order', d['error'], intent='workorder')
    text = '**Work order %s**%s · %s · %s\n\n' % (d['woNo'], ' revision %s' % d['revision'] if d['revision'] else '', d['status'], cell(d['supplier']))
    if d.get('fromQuotation'):
        text += '- Made from job %s\n' % job_numbers.display(d['fromQuotation'])
    if d['status'] == 'Issued':
        text += '- %s\n' % ('Signed copy kept' if d['signedCopy'] else 'No signed copy yet — **Upload the signed copy** on the work order')
    lines = d.get('lines') or []
    if lines:
        text += '\n' + table(['Item', '>Qty', 'Unit', '>Unit price', '>Amount'], [[cell(l.get('description'), 60), _plain(l['qty']) if l.get('qty') is not None else '—', cell(l.get('uom'), 10), rm(l.get('unitPrice')), rm(l.get('amount'))] for l in lines[:12]])
        if len(lines) > 12:
            text += '\n\n… and %d more.' % (len(lines) - 12)
    text += '\n\nSubtotal %s · SST %s · **total %s**%s\n\n[%s]' % (rm(d['subtotal']), rm(d['sst']), rm(d['total']), '' if d['currency'] == 'MYR' else ' (%s)' % d['currency'], d['ref'])
    return _out('Work order ' + str(d['woNo']), text, [d], ['Which work orders are not signed yet?'], 1, 'workorder')


def _q_packing(ctx, t, page, history):
    if not re.search(_PACK_WORD, t) or re.search(r'\b(cost|spend|spent|paid|fees?|charges?|price|rates?|rm)\b', t):
        return None
    left = _leftover(t)
    if not left and not re.search(r'\b(list|lists|show|which|what|how many|how much|total|weight|cbm|volume|latest|newest|last|recent|heaviest|biggest|largest|have|all|saved)\b', t):
        return None
    if not re.search(r'\bpacking\b', t) and not (left or re.search(r'\b(heaviest|biggest|largest|weight|cbm|volume)\b', t)):
        return None
    if not ctx.can('packing'):
        return _out('Packing lists', NO_ACCESS % 'Packing List', intent='access')
    lists = [p for p in ctx.packing_lists() if not p.get('copyOf')]
    if not lists:
        return _out('Packing lists', 'No packing list is saved yet. **Packing List → Upload packing list** reads the first one (Excel, PDF or a scan).', followups=['How do I import a packing list?'], intent='packings')
    if left:
        hit = {x['ref'] for x in ai_tools.search_packing_lists(ctx, {'query': ' '.join(left), 'limit': 20}).get('packingLists', [])}
        pick = [p for p in lists if 'packing:%s' % p.get('id') in hit]
        if not pick:
            return None if not re.search(r'\bpacking\b', t) else _out('Packing lists', 'No saved packing list matches “%s”.' % cell(' '.join(left)), followups=['What packing lists do we have?'], intent='packings')
    else:
        pick = lists
    pick.sort(key=lambda p: str(p.get('savedAt') or ''), reverse=True)
    deep = re.search(r'\b(heaviest|biggest|largest|packages|weight|cbm|volume|summar\w+|detail\w*)\b', t)
    single = len(pick) == 1 or re.search(_LATEST, t) or (deep and not re.search(r'\b(lists|all|each|every)\b', t) and re.search(r'\b(the|this|last|latest)\b.{0,16}\bpacking list\b', t))
    if single:
        d = _tool(ctx, 'get_packing_list', {'id_or_label': str(pick[0].get('id')), 'max_packages': 1})
        if not d.get('error'):
            tot = d.get('totals') or {}
            kg = tot.get('kg') if tot.get('kg') is not None else tot.get('grossKg')
            cb = tot.get('cbm') if tot.get('cbm') is not None else tot.get('volume')
            text = '**%s**%s\n\n- %s · **%s kg** · **%s CBM**' % (cell(d['label'], 70), ' · saved ' + when(d['savedAt']) if d.get('savedAt') else '', plural(int(_num(tot.get('packages')) or d['packageCount']), 'package'), num(kg), num(cb, 2))
            if d.get('heaviest'):
                text += '\n\nThe heaviest:\n\n' + table(['No.', 'Contents', '>kg each', '>CBM', 'L × W × H (cm)'], [[cell(p.get('no'), 14), cell(p.get('desc'), 44), num(p.get('kgEach') or p.get('kg')), num(p.get('cbm'), 2), str(p.get('LxWxH_cm') or '').replace('x', ' × ')] for p in d['heaviest']])
            if d.get('unmeasured'):
                text += '\n\n%s without a size — the CBM is higher once they are filled in.' % plural(len(d['unmeasured']), 'package')
            if len(pick) > 1:
                text += '\n\nThis is the latest of %d saved packing lists. Name a project for another one.' % len(pick)
            return _out('Packing list', text + '\n\n[%s]' % d['ref'], [d], ['What packing lists do we have?', 'How do I combine packages?'], 1, 'packing')
    b = [ai_tools._packing_brief(p) for p in pick[:12]]
    rows = []
    for x in b:
        tot = x['totals']
        rows.append([cell(x['label'], 44), num(tot.get('packages')), num(tot.get('kg') if tot.get('kg') is not None else tot.get('grossKg')), num(tot.get('cbm') if tot.get('cbm') is not None else tot.get('volume'), 2), when(x['savedAt'])])
    return _out('Packing lists', '**%s**%s\n\n%s\n\n%s' % (plural(len(pick), 'packing list'), '' if len(pick) <= 12 else ', the latest 12:', table(['Shipment', '>Packages', '>kg', '>CBM', 'Saved'], rows), ' '.join('[%s]' % x['ref'] for x in b[:6])),
                b, ['Show the latest packing list', 'How do I combine packages?'], len(pick), 'packings')


def _q_deliveries(ctx, t, page, history):
    m = _DL_NO.search(t)
    if not m and not re.search(_DEL_WORD, t):
        return None
    if re.search(r'\bdelivery order\b|\b(cost|spend|spent|paid|fees?|charges?|price|rates?)\b', t):
        return None
    if not ctx.can('delivery'):
        return _out('Deliveries', NO_ACCESS % 'Deliveries', intent='access')
    rows = ctx.deliveries()
    if not rows:
        return _out('Deliveries', 'No delivery is recorded yet. **Deliveries → New delivery** starts the first one.', followups=['How do I record a delivery?'], intent='deliveries')
    if m:
        k = ai_tools._key(m.group(1))
        pick = [r for r in rows if ai_tools._key(r.get('no')) == k]
        if not pick:
            return _out('Delivery not found', 'There is no delivery **%s**.' % cell(m.group(1).upper()), followups=['Which deliveries are on the way?'], intent='deliveries')
        name = ''
    else:
        pick, name = rows, ''
        span = _span(t)
        if re.search(r'\b(missing|without|no)\b.{0,16}\bphotos?\b|\bphotos?\b.{0,16}\bmissing\b', t):
            pick, name = [r for r in pick if (r.get('checklist') or {}).get('missing') and r.get('status') != 'Cancelled'], 'with photos still missing'
        elif re.search(r'\bon the (?:way|road)\b|\bin transit\b|\bnot (?:yet )?(?:delivered|arrived)\b', t):
            pick, name = [r for r in pick if r.get('status') in ('On the way', 'Loaded', 'At factory', 'At site')], 'on the way'
        elif re.search(r'\bnot as ordered\b|\bwrong lorry\b|\bmismatch\b', t):
            pick, name = [r for r in pick if r.get('mismatch')], 'where the lorry was not as ordered'
        elif re.search(r'\bwait(?:ed|ing)?\b', t):
            pick, name = sorted((r for r in pick if r.get('chargeableHours')), key=lambda r: -(_num(r.get('chargeableHours')) or 0)), 'that waited longer than the free hours'
        elif re.search(r'\bdelivered\b', t):
            pick, name = [r for r in pick if r.get('status') in ('Delivered', 'Closed')], 'delivered'
        left = _leftover(re.sub(r'\b(ordered|mismatch|wrong|transit|road|arrived|delivered|waited|longest)\b', ' ', t))
        if left:
            pick = [r for r in pick if all(w in _norm(' '.join(str(r.get(k) or '') for k in ('no', 'projectNo', 'doNo', 'woNo', 'from', 'to', 'plate', 'type', 'haulier', 'tripLabel'))) for w in map(_norm, left))]
            name += ' with “%s”' % cell(' '.join(left))
        if span:
            pick = [r for r in pick if ai_tools._in_range(_date(r.get('date')) or _date(r.get('createdAt')), span[0], span[1])]
            name += (' · ' if name else '') + span[2]
    if 'waited longer' not in name:
        pick = sorted(pick, key=lambda r: _date(r.get('date')) or _date(r.get('createdAt')), reverse=True)
    if not pick:
        return _out('Deliveries', 'No deliveries %s.' % (name.strip(' ·') or 'found'), followups=['Show the latest deliveries', 'How do I record a delivery?'], intent='deliveries')
    body = [[cell(r.get('no'), 18), day(r.get('date')), cell(' → '.join(x for x in (r.get('from'), r.get('to')) if x), 44), cell(r.get('plate') or r.get('type'), 20), cell(r.get('status'), 14),
             '%d of %d' % ((r.get('checklist') or {}).get('done') or 0, (r.get('checklist') or {}).get('total') or 0)] for r in pick[:10]]
    text = '**%s** %s\n\n%s' % (plural(len(pick), 'delivery', 'deliveries'), name.strip(' ·') + ('' if len(pick) <= 10 else ', the first 10:'), table(['Delivery', 'Date', 'Route', 'Lorry', 'Status', '>Photos'], body))
    if len(pick) == 1 and (pick[0].get('checklist') or {}).get('missing'):
        text += '\n\nPhotos still missing: %s.' % ', '.join(cell(x, 40) for x in pick[0]['checklist']['missing'][:8])
    if len(pick) == 1 and pick[0].get('chargeableHours'):
        text += '\n\nWaiting beyond the free hours: %s h.' % _plain(pick[0]['chargeableHours'], 2)
    return _out('Deliveries', text, followups=['Which deliveries are still missing photos?', 'Which deliveries are on the way?'], count=len(pick), intent='deliveries')


# ── 1D21: "which quotations end soon?" — asked at every month end; it was answered with "There are no jobs with “end”" ──
_END_WORD = r'\b(?:ends?|ending|ended|expires?|expiring|expired|expiry|run(?:s|ning)? out|valid(?:ity)?|no longer valid)\b'
_RATE_WORD = r'\b(?:quotations?|quotes?|quoted|rates?|prices?|quote data)\b'
_MON3 = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()


def _end_span(t):
    """(from, to, words) of the days a question about the end of quotations means — also days to come — or None."""
    d = today()
    month = lambda y, m: (datetime.date(y, m, 1), (datetime.date(y + m // 12, m % 12 + 1, 1) - datetime.timedelta(days=1)))   # noqa: E731
    m = re.search(r'\b(?:next|within|in)\s+(?:the\s+next\s+)?(\d{1,3})\s+(day|week|month)s?\b', t)
    if m:
        return d, d + datetime.timedelta(days=int(m.group(1)) * {'day': 1, 'week': 7, 'month': 30}[m.group(2)]), 'in the next %s %ss' % (m.group(1), m.group(2))
    m = re.search(r'\b(this|next|last)\s+(week|month|year)\b', t)
    if m:
        k = {'this': 0, 'next': 1, 'last': -1}[m.group(1)]
        if m.group(2) == 'week':
            a = d - datetime.timedelta(days=d.weekday() - 7 * k)
            return a, a + datetime.timedelta(days=6), m.group(0)
        if m.group(2) == 'year':
            return datetime.date(d.year + k, 1, 1), datetime.date(d.year + k, 12, 31), str(d.year + k)
        n = d.year * 12 + d.month - 1 + k
        return month(n // 12, n % 12 + 1) + (m.group(0),)
    if re.search(r'\b(today|tomorrow)\b', t):
        a = d + datetime.timedelta(days=1 if 'tomorrow' in t else 0)
        return a, a, 'tomorrow' if 'tomorrow' in t else 'today'
    m = re.search(r'\b(?:in|of|by|for|end(?:s|ing)?)\s+(%s)[a-z]*\b(?:\s+(20\d\d))?' % '|'.join(_MON3), t)
    if m:
        n = _MON3.index(m.group(1)) + 1
        a, b = month(int(m.group(2)) if m.group(2) else d.year + (n < d.month), n)      # the one to come
        return a, b, 'in ' + a.strftime('%B %Y')
    return None


def _q_ending(ctx, t, page, history):
    if not re.search(_END_WORD, t) or not re.search(_RATE_WORD, t) or re.search(r'\bjobs?\b|' + _INV_WORD + '|' + _WO_WORD + '|' + _DEL_WORD + '|' + _PACK_WORD, t):
        return None
    span, past = _end_span(t), re.search(r'\b(?:ended|expired|no longer valid)\b', t)
    names = [w for w in _leftover(re.sub(_END_WORD + '|' + _RATE_WORD + r'|\b(?:soon|soonest|until|till|data|fixed|kept|valid|suppliers?|forwarders?|hauliers?|next|within|coming|longer)\b', ' ', t))]
    if not span and not names and not re.search(r'\b(?:which|what|any|soon|soonest|list|show|how many|when|expired|ended)\b', t):
        return None
    if not ctx.can('quotedata'):
        return _out('Quote Data', NO_ACCESS % 'Quote Data', intent='access')
    import lorry_quotes
    import quote_records
    rows = [(x.get('validUntil'), 'Quotation ' + str(x.get('recordNo') or ''), x.get('supplier'), '%s → %s' % (x.get('origin') or '', x.get('destination') or '')) for x in quote_records.listing() if not x.get('withdrawn')]
    for x in lorry_quotes.list_quotes():
        ways = list(dict.fromkeys('%s → %s' % (v.get('from') or 'any place', v.get('to') or 'any place') for v in x.get('lines') or [] if v.get('from') or v.get('to')))
        rows.append((x.get('validUntil'), 'Lorry quote' + (' ' + str(x['ref']) if x.get('ref') else ''), x.get('supplier'), ', '.join(ways[:2]) + (' and %d more' % (len(ways) - 2) if len(ways) > 2 else '')))
    kind = 'Lorry quote' if re.search(r'\b(?:lorry|lorries|hauliers?|haulage)\b', t) else ''
    rows = [r for r in rows if r[0] and r[1].startswith(kind)]
    said = {r[2] for r in rows if any(len(_letters(n)) > 4 and _letters(n) in _letters(t) for n in (r[2], ' '.join(str(r[2] or '').split()[:3])))}
    if said:                                                  # a supplier by its name
        rows, names = [r for r in rows if r[2] in said], [min(said, key=len)]
    elif names:
        rows = [r for r in rows if all(w in ' '.join(str(v or '') for v in r).lower() for w in names)]
        if not rows:
            return None                                       # named something Quote Data does not have: the other answers look for it
    d, one = today(), {'Lorry quote': 'lorry quote'}.get(kind, 'quotation')
    if not span:
        span = (d - datetime.timedelta(days=90), d - datetime.timedelta(days=1), 'in the last 90 days') if past else None if names else (d, d + datetime.timedelta(days=30), 'in the next 30 days')
    if past and span and span[0] < d <= span[1]:
        span = (span[0], d - datetime.timedelta(days=1), span[2])      # "ended this month": up to yesterday
    word = 'ended' if past and span and span[1] < d else 'end'
    pick = sorted((r for r in rows if not span or span[0].isoformat() <= r[0] <= span[1].isoformat()), key=lambda r: (r[0], str(r[2])), reverse=bool(past))
    of = ' of “%s”' % cell(' '.join(names), 40) if names else ''
    if not pick:
        nxt = min((r for r in rows if r[0] >= d.isoformat()), default=None, key=lambda r: r[0])
        return _out('Quote Data', 'No %s%s in Quote Data %s %s.%s' % (one, of, 'ended' if word == 'ended' else 'ends', span[2], ' The next one to end: %s of %s, on %s.' % (nxt[1], cell(nxt[2], 40), day(nxt[0])) if nxt else ''), intent='quotedata')
    lead = '**%s**%s in Quote Data%s' % (plural(len(pick), one), of, ' %s %s' % (word if len(pick) > 1 or word == 'ended' else 'ends', span[2]) if span else '')
    text = lead + (', the first 15:' if len(pick) > 15 else ':') + '\n\n' + table(['Ends', 'What', 'Supplier', 'Route or service'], [[day(a), cell(b, 34), cell(c, 36), cell(e, 46)] for a, b, c, e in pick[:15]])
    return _out('Quote Data', text + '\n\nIn **Quote Data** a supplier\'s page has the button **Ask for new rates**.', followups=['Which quotations have expired?' if 'next month' in t else 'Which quotations end next month?'], intent='quotedata', count=len(pick))


def _q_trips(ctx, t, page, history):
    m = _TRIP_NO.search(t)
    if not m and not re.search(r'\b(?:transport requests?|trip requests?|open trips|trips? (?:waiting|not quoted|open))\b', t):
        return None
    if not ctx.can('quotedata'):
        return _out('Transport requests', NO_ACCESS % 'Quote Data', intent='access')
    if m:
        d = _tool(ctx, 'get_trip_request', {'id_or_number': 'T-%04d' % int(m.group(1))})
        if d.get('error'):
            return _out('Request not found', 'There is no transport request **T-%04d**.' % int(m.group(1)), intent='trip')
        text = '**Request %s** · %s\n\n- %s → %s%s' % (d['tripNo'], d['status'] or 'open', cell(d['from'], 60), cell(d['to'], 60), ' · %s km' % num(d['roadKm']) if d.get('roadKm') else '')
        if d['customer']:
            text += '\n- Customer: ' + cell(d['customer'], 60)
        if d['lorries']:
            text += '\n- Asked for: ' + ', '.join(cell(x, 40) for x in d['lorries'])
        if d['supplierOffers']:
            text += '\n\n' + table(['Supplier', 'Offer', '>Rate'], [[cell(o.get('supplier'), 34), cell(o.get('line'), 60), rm(o.get('rateRM'))] for o in d['supplierOffers']])
        return _out('Request ' + d['tripNo'], text + '\n\n[%s]' % d['ref'], [d], intent='trip', count=1)
    r = _tool(ctx, 'search_trip_requests', {'query': ' '.join(_leftover(t)), 'limit': 10})
    if not r['count']:
        return _out('Transport requests', 'There are no transport requests%s.' % (' with “%s”' % cell(' '.join(_leftover(t))) if _leftover(t) else ' yet'), intent='trips')
    return _out('Transport requests', '**%s**\n\n%s\n\n%s' % (plural(r['count'], 'transport request'), table(['Request', 'Route', 'Customer', 'Status', '>km'],
                [[x['tripNo'], cell(x['from'] + ' → ' + x['to'], 50), cell(x['customer'], 26), x['status'], num(x['roadKm'])] for x in r['requests']]), ' '.join('[%s]' % x['ref'] for x in r['requests'][:6])), r['requests'], count=r['count'], intent='trips')


def _approvals(ctx, t):
    """"What is waiting for me / for approval" without naming what: jobs and invoices together."""
    if not re.search(r'\b(what|anything|which|how many|show|list)\b.{0,40}(?:%s|\bfor me\b)|^(?:approvals?|pending|my approvals?|to ?-?do|my tasks?)[?. ]*$' % _WAIT, t):
        return None
    if re.search('|'.join((_JOB_WORD, _INV_WORD, _WO_WORD, _PACK_WORD, _DEL_WORD, _TRIP_WORD)), t):
        return None
    parts, objs = [], []
    if ctx.can('quotation'):
        rows = [r for r in _jobs(ctx, t)[0] if r['status'] in ('Manager Review', 'COO Review')]
        objs += rows
        parts.append('**%s** with the manager%s' % (plural(len(rows), 'job'), '\n\n' + _job_table(rows[:6]) if rows else '.'))
    if ctx.can('verification'):
        rv = [job_numbers.tree(ai_tools._review_brief(d)) for d in ctx.reviews() if str(d.get('workflowStage')) in ('COO_REVIEW', 'MANAGER_REVIEW', 'RETURNED_MANAGER')]
        objs += rv
        show = lambda l: '\n\n' + table(['Invoice', 'Supplier', '>NET'], [[cell(x['invoiceRef'], 24), cell(x['supplier'], 34), rm(x['netRM'])] for x in l[:6]]) + '\n\n' + ' '.join('[%s]' % x['ref'] for x in l[:4]) if l else '.'   # noqa: E731
        parts.append('**%s** with the manager%s' % (plural(len(rv), 'invoice'), show(rv)))
        last = [job_numbers.tree(ai_tools._review_brief(d)) for d in ctx.reviews() if str(d.get('workflowStage')) == 'WITH_COO']      # 1D85
        objs += last
        if last:
            parts.append('**%s** with the COO%s' % (plural(len(last), 'invoice'), show(last)))
    if not parts:
        return None
    return _out('Waiting for approval', '\n\n'.join(parts), objs, ['How do I approve a job?'], len(objs), 'approvals')


# ── "this job", "it": the record on the page, or the one the last answer was about ───────────────
def _this(ctx, t, page, history):
    if not re.search(r'\b(this|that|it|its|here|the same)\b', t) or re.search(r'\bthis (?:week|month|year|quarter)\b', t):
        return None
    facts = page.get('facts') if isinstance(page, dict) and isinstance(page.get('facts'), dict) else {}
    ref = ''
    for k in ('openQuotation', 'openWorkOrder', 'openReview'):
        if isinstance(facts.get(k), dict) and facts[k].get('ref'):
            ref = str(facts[k]['ref'])
    if not ref:
        for h in reversed(history or []):
            m = re.search(r'\[((?:quote|review|packing|wo):[\w-]{1,64})\]', str((h or {}).get('answer') or ''))
            if m:
                ref = m.group(1)
                break
    if not ref:
        if re.search(r'\b(?:this|that) (?:job|quotation|quote|rate|price|invoice|review|work order|supplier)\b|\b(?:supplier|cheapest|lowest|fees?|rate)\b.{0,16}\bhere\b', t):
            return _out('Which one?', 'Open the job, invoice or work order first and ask again, or give me its number — for example “status of J-12”.', followups=['Show the latest jobs', 'Which invoices are still open?'], intent='which')
        return None
    kind, rid = ref.split(':', 1)
    if kind == 'quote' and ctx.can('quotation') and re.search(r'\b(normal|history|reasonable|too high|expensive|fair|before|past|explain the fees|fees?)\b', t):
        d = next((x for x in ctx.quotations() if str(x.get('id')) == rid), None)
        return (_job_history(ctx, d) or _job_one(ctx, d, t)) if d else None
    if kind == 'quote' and ctx.can('quotation') and re.search(r'\b(status|approv\w+|supplier\w*|price\w*|total|cheap\w*|lowest|compare|summar\w+|who|where|route|weight|cbm|sent back|returned|about|details?)\b', t):
        d = next((x for x in ctx.quotations() if str(x.get('id')) == rid), None)
        return _job_one(ctx, d, t) if d else None
    if kind == 'review' and ctx.can('verification'):
        d = next((x for x in ctx.reviews() if str(x.get('id')) == rid), None)
        return _review_one(ctx, d) if d else None
    if kind == 'wo' and ctx.can('workorder'):
        return _wo_one(_tool(ctx, 'get_work_order', {'id_or_number': rid}))
    return None


def _stands_out(ctx, t):
    if not re.search(r'\bstands? out\b|\b(?:overview|summary|highlights?|insights?)\b.{0,24}\b(?:figures|costs?|spend\w*|records|year)\b|\bsummar\w+ (?:the |our )?(?:figures|costs?|spend\w*)\b', t) or not ctx.can('journey'):
        return None
    import assistant_costs
    return assistant_costs.stands_out(ctx, t)


def _money(ctx, t):
    import assistant_costs
    return assistant_costs.answer(ctx, t)


def _job_history(ctx, doc):
    """Every priced fee of a job: the lowest offer next to what the same fee cost before, in the same billing unit."""
    if not ctx.can('journey'):
        return None
    import statistics
    import cost_history
    import fee_map
    past = {}
    for e in ctx.history_entries():
        if e.get('unitRate') is None or (e.get('source') == 'quotation' and e.get('ref') == doc.get('quotationNumber')):
            continue
        for ty in fee_map.classify(e['feeText']).types[:1]:
            past.setdefault((ty, cost_history.uom_class(e.get('uom'))), []).append(e['unitRate'])
    names = {s.get('id'): s.get('name') for s in doc.get('suppliers') or []}
    rows = []
    for sec in doc.get('sections') or []:
        for r in sec.get('rows') or []:
            bids = [(_num(b.get('rate')), b, names.get(k)) for k, b in (r.get('bids') or {}).items() if isinstance(b, dict) and not b.get('notApplicable') and _num(b.get('rate')) and str(b.get('fx') or '1') in ('1', '1.0', '')]
            if not bids:
                continue
            rate, b, who = min(bids, key=lambda x: x[0])
            ty = fee_map.classify(r.get('name') or '').types[:1]
            pool = past.get((ty[0], cost_history.uom_class(b.get('uom')))) if ty else None
            mid = statistics.median(pool) if pool and len(pool) >= 3 else None
            rows.append([cell(r.get('name'), 40), '%s · %s' % (rm(rate), cell(who, 18)), cell(b.get('uom'), 12), rm(mid) if mid else '—', len(pool) if pool else '—', '%+d%%' % round((rate - mid) / mid * 100) if mid else 'too few records'])
    if not rows:
        return None
    ref = 'quote:%s' % doc.get('id')
    return _out('Against earlier prices', '**Job %s** — the lowest offer of each fee against the middle price recorded before, in the same billing unit:\n\n%s\n\nAll routes and sizes are taken together, so freight and transport are only a rough guide: **Last Price** in the job compares the same route.\n\n[%s]'
                % (job_numbers.display(doc.get('quotationNumber')) or '', table(['Fee', 'Lowest offer', 'Unit', '>Middle price', '>Records', '>Difference'], rows[:16]), ref), [job_numbers.tree(ai_tools._quote_brief(doc))], ['Which supplier is cheapest on this job?'], len(rows), 'history')


# ── the way in ───────────────────────────────────────────────────────────────────────────────────
def answer(ctx, question, page=None, history=None):
    t = tidy(question)
    if not t:
        return None
    page = page if isinstance(page, dict) else {}
    view = str(page.get('view') or '')
    for step in (lambda: _small_talk(ctx, t, page), lambda: _sums(ctx, t), lambda: _draft(ctx, t, page), lambda: _howto(ctx, t, view), lambda: _boxes(ctx, t), lambda: _terms(ctx, t),
                 lambda: _for_me(ctx, t), lambda: _named_invoice(ctx, t), lambda: _approvals(ctx, t), lambda: _this(ctx, t, page, history), lambda: _stands_out(ctx, t),
                 lambda: _q_workorders(ctx, t, page, history), lambda: _q_reviews(ctx, t, page, history), lambda: _q_packing(ctx, t, page, history),
                 lambda: _q_deliveries(ctx, t, page, history), lambda: _q_trips(ctx, t, page, history), lambda: _q_ending(ctx, t, page, history), lambda: _q_jobs(ctx, t, page, history),
                 lambda: _money(ctx, t)):
        try:
            out = step()
        except Exception as exc:  # noqa: BLE001 — one kind of question failing must not end the chat
            print('Built-in answer: %s: %s' % (type(exc).__name__, str(exc)[:160]), flush=True)
            out = None
        if out:
            return out
    return None


def _ideas(ctx, page=None):
    """Three questions that have an answer in the records of today."""
    out = []
    if ctx.can('quotation'):
        out.append('Which jobs are waiting for approval?')
    if ctx.can('verification'):
        out.append('Which invoices are still open?')
    if ctx.can('journey'):
        try:
            newest = max((r for r in ctx.fee_records() if ai_tools._project_of(r) and not r.get('_archived')), key=lambda r: _date(r.get('invoiceDate')), default=None)
            if newest:
                out.append('Total cost of %s' % ai_tools._project_of(newest))
        except Exception:  # noqa: BLE001
            pass
    if len(out) < 3:
        out.append('How do I create a job?')
    return out[:3]


def nothing_found(ctx, question, page=None):
    """The fee engine found nothing: look for the named things everywhere, else say plainly what can be asked."""
    left = _leftover(tidy(question))
    left = [w for w in left if w not in _COMMON and (len(w) > 2 or re.search(r'\d', w)) and not (w.isdigit() and len(w) < 4)]
    parts, objs, n = [], [], 0
    if left:
        q = ' '.join(left)
        for module, tool, key, label, line in (
                ('quotation', 'search_quotations', 'quotations', 'Jobs', lambda x: '%s · %s · %s' % (x['quotationNumber'] or '—', cell(x['project'] or x['destination'], 40), STATUS.get(x['status'], x['status']))),
                ('verification', 'search_invoice_reviews', 'reviews', 'Checked invoices', lambda x: '%s · %s · %s' % (cell(x['invoiceRef'], 24), cell(x['supplier'], 30), rm(x['netRM']))),
                ('workorder', 'search_work_orders', 'workOrders', 'Work orders', lambda x: '%s · %s · %s' % (x['woNo'], cell(x['supplier'], 30), rm(x['total']))),
                ('packing', 'search_packing_lists', 'packingLists', 'Packing lists', lambda x: cell(x['label'], 60)),
                ('quotedata', 'search_trip_requests', 'requests', 'Transport requests', lambda x: '%s · %s → %s' % (x['tripNo'], cell(x['from'], 30), cell(x['to'], 30)))):
            if not ctx.can(module):
                continue
            try:
                r = _tool(ctx, tool, {'query': q, 'limit': 4})
            except Exception:  # noqa: BLE001
                continue
            if r.get('count'):
                n += r['count']
                objs += r[key]
                parts.append('**%s** (%d)\n' % (label, r['count']) + '\n'.join('- %s [%s]' % (line(x), x['ref']) for x in r[key]))
    if parts:
        return _out('Found in the records', 'This is what the records have for “%s”:\n\n%s' % (cell(' '.join(left), 60), '\n\n'.join(parts)), objs, _ideas(ctx, page), n, 'found')
    t = tidy(question)
    if re.search(r'\b(weather|news|market|exchange rate|currency|holidays?|congestion|vessel schedule|sailing|translate|internet|google|web ?site)\b', t):
        return _out('Not in the records', 'That is outside your own records, and I can only look it up when Claude is available. For now I can answer from what is in the system:\n\n' + _abilities(ctx).split('\n\n', 1)[1], followups=_ideas(ctx, page), intent='help', sure=True)
    lead = 'I found nothing in the records for “%s”. Check the spelling, or try the project number.' % cell(' '.join(left), 60) if left else 'I did not understand that question.'
    return _out('Nothing found', lead + '\n\n' + _abilities(ctx), followups=_ideas(ctx, page), intent='help', sure=False)
