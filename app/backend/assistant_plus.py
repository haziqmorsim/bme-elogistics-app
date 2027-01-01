"""1C23 · Ask AI — questions the general engine answered badly, answered from the data first.

  · a time period in the question ("上个月", "last month", "this year", "Nov 2026", "11月") filters the fee lines
  · cost per km on a route ("Boilermech 到 ISPOC 每公里多少钱") — Google Maps km of the route (route_km_data.js)
  · the most expensive projects ("哪个项目最贵") — summed per project, not single fee lines
  · how many invoices from a supplier — distinct invoice numbers, not fee lines
  · the cheapest supplier for a fee — median rate per billing unit, compared only on the same unit
A question in Chinese gets the answer in Chinese. Nothing is estimated: every figure is a sum or a median of
recorded ACTUAL fee lines, and the lines are listed as evidence.
"""
import datetime
import json
import re
import statistics
from collections import defaultdict
from pathlib import Path

import place_canon

ROOT = Path(__file__).resolve().parent.parent
CJK = re.compile(r'[一-鿿]')
MONTHS = {m: i + 1 for i, m in enumerate(('jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'))}


def zh(question):
    return bool(CJK.search(question or ''))


def _t(question, en, cn):
    return cn if zh(question) else en


def _rm(v):
    return 'RM ' + f'{v:,.2f}'


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _date(r):
    d = str(r.get('invoiceDate') or r.get('quoteDate') or '')
    return d[:10] if re.match(r'^\d{4}-\d{2}-\d{2}', d) else ''


def _actual(records):
    return [r for r in records if str(r.get('basis') or 'ACTUAL').upper() != 'QUOTED' and _num(r.get('netRM')) is not None
            and not r.get('_archived')]


# ── time period ──
def period(question, today=None):
    """(start, end, label_en, label_zh, the question without the period words) or None."""
    q = question or ''
    today = today or (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)).date()   # Malaysia's day, also on a server in UTC
    first = today.replace(day=1)

    def month(y, m):
        a = datetime.date(y, m, 1)
        b = (datetime.date(y + (m == 12), m % 12 + 1, 1) - datetime.timedelta(days=1))
        return a, b

    rules = [
        (r'上个?月|上月|last\s+month|previous\s+month', lambda: month((first - datetime.timedelta(days=1)).year, (first - datetime.timedelta(days=1)).month)),
        (r'这个?月|本月|this\s+month', lambda: month(today.year, today.month)),
        (r'今年|this\s+year', lambda: (datetime.date(today.year, 1, 1), datetime.date(today.year, 12, 31))),
        (r'去年|last\s+year', lambda: (datetime.date(today.year - 1, 1, 1), datetime.date(today.year - 1, 12, 31))),
    ]
    for rx, fn in rules:
        m = re.search(rx, q, re.I)
        if m:
            a, b = fn()
            return a, b, _plabel(a, b), _plabel(a, b, True), (q[:m.start()] + ' ' + q[m.end():]).strip()
    m = re.search(r'\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(20\d\d)\b', q, re.I) or \
        re.search(r'\b(20\d\d)[-/](0?[1-9]|1[0-2])\b', q)
    if m:
        if m.group(1).isdigit():
            y, mo = int(m.group(1)), int(m.group(2))
        else:
            y, mo = int(m.group(2)), MONTHS[m.group(1)[:3].lower()]
        a, b = month(y, mo)
        return a, b, _plabel(a, b), _plabel(a, b, True), (q[:m.start()] + ' ' + q[m.end():]).strip()
    m = re.search(r'(?:(20\d\d)\s*年\s*)?(1[0-2]|0?[1-9])\s*月(?!份?\s*以)', q)
    if m:
        mo = int(m.group(2))
        y = int(m.group(1)) if m.group(1) else (today.year if mo <= today.month else today.year - 1)
        a, b = month(y, mo)
        return a, b, _plabel(a, b), _plabel(a, b, True), (q[:m.start()] + ' ' + q[m.end():]).strip()
    return None


def _plabel(a, b, cn=False):
    if a.day == 1 and b.month == a.month and b.year == a.year:
        return f'{a.year}年{a.month}月' if cn else a.strftime('%b %Y')
    return f'{a.year}年' if cn else str(a.year)


def in_period(records, p):
    a, b = p[0].isoformat(), p[1].isoformat()
    return [r for r in records if a <= _date(r) <= b]


# ── route km (same data as route_km_table.js) ──
_ROUTES = None


def _route_data():
    global _ROUTES
    if _ROUTES is None:
        try:
            txt = (ROOT / 'web' / 'route_km_data.js').read_text(encoding='utf-8')
            _ROUTES = json.loads(txt[txt.index('{'):txt.rindex('}') + 1])
        except (OSError, ValueError):
            _ROUTES = {'routes': {}, 'places': {}}
    return _ROUTES


def route_km(a, b):
    """Road km between two place ids (either direction), or (road to Westport + sea) to a port across the sea."""
    R = _route_data()['routes']
    leg = lambda x, y: R.get(f'{x}>{y}') or R.get(f'{y}>{x}')
    d = leg(a, b)
    if d:
        return d['km'], d.get('mode', 'road')
    if b.startswith('S_') and leg('PK', b):
        road = 0 if a == 'PK' else (leg(a, 'PK') or {}).get('km')
        if road is not None:
            return round(road + leg('PK', b)['km'], 1), 'road+sea'
    return None, ''


def place_name(pid):
    return (_route_data()['places'].get(pid) or {}).get('name', pid).split(',')[0]


def _ends(question):
    import cost_history
    for rx in cost_history._ROUTE_PATTERNS:
        m = rx.search(question)
        if m:
            a, b = place_canon.canon(m.group(1)), place_canon.canon(m.group(2))
            if a and b and 'X' not in (a, b):
                return a, b
    # two known places named anywhere in the question, in the order written
    found = []
    for piece in re.split(r'\s*(?:到|去|至|→|->|\bto\b|\band\b|和|,|，)\s*', question, flags=re.I):
        pid = place_canon.canon(piece.strip())
        if pid and pid != 'X' and pid not in found:
            found.append(pid)
    return tuple(found[:2]) if len(found) >= 2 else None


_NOT_TRIP = re.compile(r'\b(toll|waiting|standby|stand-by|detention|permit|escort|police|parking|crane|forklift|lifting|surcharge|insurance|storage|'
                       r'demurrage|overtime|labou?r|loading|unloading|handling|admin|documentation|fuel)\b', re.I)


def _trip(r):
    desc = str(r.get('description') or '')
    if _NOT_TRIP.search(desc):
        return False
    return bool(re.match(r'0[27]', str(r.get('code') or ''))) or bool(re.search(
        r'\b(lorry|trailer|truck|haulage|transport(ation)?|delivery|prime mover|low ?bed)\b', str(r.get('description') or ''), re.I))


# ── intents ──
def _per_km(question, records):
    if not re.search(r'per\s*km|/\s*km|每\s*(公里|km)|一公里|cost\s+per\s+kilomet', question, re.I):
        return None
    ends = _ends(question)
    if not ends:
        return {'title': _t(question, 'Cost per km — which route?', '每公里费用 — 哪一条路线？'), 'answer': _t(question,
                'Name the two places, for example “Cathay Klang to BACRE Gebeng cost per km”.',
                '请写出起点和终点，例如“Cathay Klang 到 BACRE Gebeng 每公里多少钱”。')}
    a, b = ends
    km, mode = route_km(a, b)
    if not km:
        return {'title': _t(question, 'Route not surveyed yet', '这条路线还没有公里数'), 'answer': _t(question,
                f'There is no km yet for {place_name(a)} → {place_name(b)}. It is filled automatically the first time an invoice for this route is scanned in Invoice Intelligence.',
                f'{place_name(a)} → {place_name(b)} 还没有公里数。第一次在 Invoice Intelligence 扫描这条路线的 invoice 时会自动算好。')}
    rows = [r for r in _actual(records) if {place_canon.canon(r.get('origin')), place_canon.canon(r.get('dest'))} == {a, b} and _trip(r)]
    p = period(question)
    if p:
        rows = in_period(rows, p)
    # 1C40: each line divided by its own km — the same as its details, its map and Insights (fee_km): a lorry line by the
    # road it drives × its trips, the km billed when the invoice prints them
    import fee_km
    rates, kms = [], {}
    for r in rows:
        net = _num(r.get('netRM'))
        f = fee_km.fee_km(r) or {}
        total = f.get('total') or km
        if net and total:
            rates.append((r, net / total))
            kms[id(r)] = (total, f.get('trips') or 1, fee_km.lorry_t(r))
    rates.sort(key=lambda x: _date(x[0]), reverse=True)
    head = f'{place_name(a)} → {place_name(b)}: {km:,.1f} km' + (' (Google Maps)' if mode == 'road' else ' (road to Westport + sea lane)')
    if not rates:
        return {'title': head, 'answer': _t(question, f'{head}. No lorry / transport fee lines on this route yet' + (f' in {p[2]}' if p else '') + '.',
                f'{head}。这条路线' + (f'在 {p[3]} ' if p else '') + '还没有运输费用记录。')}
    vals = [v for _, v in rates]
    med = statistics.median(vals)
    latest = rates[0]
    table = {'columns': [_t(question, 'Date', '日期'), _t(question, 'Project', '项目'), _t(question, 'Supplier', '供应商'), _t(question, 'Fee', '费用'),
                         'NET RM', 'km', _t(question, 'Lorry', '车型'), 'RM / km'],
             'rows': [[_date(r) or '—', r.get('shipment') or '—', r.get('supplier') or '—', (r.get('description') or '')[:60],
                       f"{_num(r['netRM']):,.2f}", fee_km.fmt(kms[id(r)][0]) + (f' ({kms[id(r)][1]:g} trips)' if kms[id(r)][1] > 1 else ''),
                       (kms[id(r)][2] or {}).get('label', '—'), f'{v:,.2f}'] for r, v in rates[:30]]}
    ans = _t(question,
             f'{head}. {len(rates)} transport line(s){" in " + p[2] if p else ""}: median RM {med:,.2f} per km '
             f'(range RM {min(vals):,.2f} – {max(vals):,.2f}). Latest: {_date(latest[0]) or "no date"}, {latest[0].get("supplier") or "—"}, '
             f'{_rm(_num(latest[0]["netRM"]))} = RM {latest[1]:,.2f}/km.',
             f'{head}。{len(rates)} 笔运输费用{"（" + p[3] + "）" if p else ""}：中位数每公里 RM {med:,.2f}'
             f'（最低 RM {min(vals):,.2f} – 最高 RM {max(vals):,.2f}）。最近一笔：{_date(latest[0]) or "无日期"}，{latest[0].get("supplier") or "—"}，'
             f'{_rm(_num(latest[0]["netRM"]))} = 每公里 RM {latest[1]:,.2f}。')
    return {'title': _t(question, 'Cost per km', '每公里费用') + ' · ' + head, 'answer': ans, 'plusTable': table, 'records': [r for r, _ in rates]}


def _project_key(s):
    s = str(s or '').strip()
    m = re.match(r'^([A-Z]{2}\d{3,5}[A-Z]?)', s.upper())
    return m.group(1) if m else s


def _top_projects(question, records):
    if not re.search(r'(哪个|哪些|什么)?\s*项目.{0,6}(最贵|最高|最多|花最多|排名)|(最贵|花最多).{0,4}项目|most\s+expensive\s+(project|shipment)s?|'
                     r'top\s+\d*\s*(project|shipment)s?|biggest\s+(project|shipment)s?|(project|shipment)s?\s+(ranking|by\s+cost)', question, re.I):
        return None
    rows = _actual(records)
    p = period(question)
    if p:
        rows = in_period(rows, p)
    g = defaultdict(lambda: {'net': 0.0, 'n': 0, 'sup': set(), 'dest': defaultdict(float), 'first': '', 'last': ''})
    for r in rows:
        k = _project_key(r.get('shipment') or r.get('projectNo'))
        if not k:
            continue
        x = g[k]
        x['net'] += _num(r['netRM'])
        x['n'] += 1
        if r.get('supplier'):
            x['sup'].add(r['supplier'])
        x['dest'][str(r.get('dest') or '—')] += _num(r['netRM'])
        d = _date(r)
        if d:
            x['first'] = min(x['first'] or d, d)
            x['last'] = max(x['last'], d)
    top = sorted(g.items(), key=lambda kv: -kv[1]['net'])[:10]
    if not top:
        return None
    table = {'columns': ['#', _t(question, 'Project', '项目'), 'NET RM', _t(question, 'Fee lines', '费用笔数'), _t(question, 'Main destination', '主要目的地'),
                         _t(question, 'Suppliers', '供应商'), _t(question, 'Invoice dates', '发票日期')],
             'rows': [[str(i + 1), k, f"{v['net']:,.2f}", str(v['n']), max(v['dest'].items(), key=lambda kv: kv[1])[0][:40], str(len(v['sup'])),
                       (v['first'] + ' – ' + v['last']) if v['first'] else '—'] for i, (k, v) in enumerate(top)]}
    k0, v0 = top[0]
    ans = _t(question, f'The most expensive project{" in " + p[2] if p else ""} is {k0}: {_rm(v0["net"])} over {v0["n"]} fee lines. '
                       f'The top {len(top)} are listed below (all fee lines of each project added up).',
             f'{"（" + p[3] + "）" if p else ""}花费最高的项目是 {k0}：{_rm(v0["net"])}，共 {v0["n"]} 笔费用。下面是前 {len(top)} 个项目（每个项目的所有费用加总）。')
    return {'title': _t(question, 'Projects by total cost', '项目总费用排名'), 'answer': ans, 'plusTable': table}


def _suppliers(records):
    return sorted({str(r.get('supplier') or '').strip() for r in records if r.get('supplier')}, key=len, reverse=True)


def _find_supplier(question, records):
    q = question.upper()
    for s in _suppliers(records):
        core = re.sub(r'\b(SDN|BHD|BERHAD|S/B|SB)\b\.?', '', s.upper()).strip(' .,')
        if len(core) >= 3 and re.search(r'(?<![A-Z0-9])' + re.escape(core.split()[0]) + r'(?![A-Z0-9])', q) and \
                (len(core.split()) == 1 or core.split()[0] not in ('THE', 'PT', 'CV')):
            return s
    return None


def _invoice_count(question, records):
    if not re.search(r'how\s+many\s+invoices?|number\s+of\s+invoices?|几张|多少张|多少份|invoice\s+count|发票.{0,4}(几|多少)', question, re.I):
        return None
    sup = _find_supplier(question, records)
    rows = _actual(records)
    if sup:
        rows = [r for r in rows if str(r.get('supplier') or '').strip() == sup]
    p = period(question)
    if p:
        rows = in_period(rows, p)
    inv = defaultdict(lambda: {'net': 0.0, 'n': 0, 'date': '', 'proj': set()})
    for r in rows:
        ref = str(r.get('invoiceRef') or '').strip()
        if not ref:
            continue
        x = inv[ref]
        x['net'] += _num(r['netRM'])
        x['n'] += 1
        x['date'] = max(x['date'], _date(r))
        if r.get('shipment'):
            x['proj'].add(_project_key(r['shipment']))
    lst = sorted(inv.items(), key=lambda kv: kv[1]['date'], reverse=True)
    who = sup or _t(question, 'all suppliers', '所有供应商')
    table = {'columns': [_t(question, 'Invoice', '发票号'), _t(question, 'Date', '日期'), _t(question, 'Projects', '项目'), _t(question, 'Fee lines', '费用笔数'), 'NET RM'],
             'rows': [[k, v['date'] or '—', ', '.join(sorted(v['proj']))[:40] or '—', str(v['n']), f"{v['net']:,.2f}"] for k, v in lst[:40]]}
    total = sum(v['net'] for _, v in lst)
    ans = _t(question, f'{who}{" in " + p[2] if p else ""}: {len(lst)} invoice(s), {sum(v["n"] for _, v in lst)} fee lines, {_rm(total)} NET.',
             f'{who}{"（" + p[3] + "）" if p else ""}：共 {len(lst)} 张发票，{sum(v["n"] for _, v in lst)} 笔费用，NET 合计 {_rm(total)}。')
    return {'title': _t(question, 'Invoices', '发票数量') + ' · ' + who, 'answer': ans, 'plusTable': table}


def _fee_of(question):
    import assistant_engine as ae
    low = question.lower()
    for key, words in ae.FEE_KEYWORDS.items():
        for w in words:
            if w.lower() in low:
                return key, [x.lower() for x in words]
    return None


def _cheapest(question, records):
    if not re.search(r'cheapest|lowest|最便宜|最低|便宜', question, re.I):
        return None
    fee = _fee_of(question)
    if not fee:
        return None
    key, words = fee
    rows = [r for r in _actual(records) if any(w in (str(r.get('description') or '') + ' ' + str(r.get('service') or '')).lower() for w in words)]
    p = period(question)
    if p:
        rows = in_period(rows, p)
    by_unit = defaultdict(list)
    for r in rows:
        q = _num(r.get('quantity')) or 1
        if q <= 0:
            continue
        by_unit[str(r.get('uom') or 'LOT').upper().strip() or 'LOT'].append((r, _num(r['netRM']) / q))
    if not by_unit:
        return None
    unit, items = max(by_unit.items(), key=lambda kv: len(kv[1]))
    sup = defaultdict(list)
    for r, v in items:
        sup[str(r.get('supplier') or '—')].append((v, _date(r)))
    ranked = sorted(sup.items(), key=lambda kv: statistics.median(v for v, _ in kv[1]))
    table = {'columns': ['#', _t(question, 'Supplier', '供应商'), _t(question, 'Median per ', '中位数 / ') + unit, _t(question, 'Lowest – highest', '最低 – 最高'),
                         _t(question, 'Lines', '笔数'), _t(question, 'Latest', '最近')],
             'rows': [[str(i + 1), s, f'{statistics.median(v for v, _ in xs):,.2f}', f'{min(v for v, _ in xs):,.2f} – {max(v for v, _ in xs):,.2f}', str(len(xs)),
                       max((d for _, d in xs), default='') or '—'] for i, (s, xs) in enumerate(ranked[:12])]}
    s0, x0 = ranked[0]
    other = sum(len(v) for u, v in by_unit.items() if u != unit)
    ans = _t(question, f'For {key.upper()} per {unit}{" in " + p[2] if p else ""}, the lowest median rate is {s0}: RM {statistics.median(v for v, _ in x0):,.2f} '
                       f'({len(x0)} line(s)). Only lines billed per {unit} are compared' + (f'; {other} line(s) billed in other units are left out' if other else '') + '.',
             f'{key.upper()}（按 {unit} 计{"，" + p[3] if p else ""}）中位数最低的是 {s0}：RM {statistics.median(v for v, _ in x0):,.2f}（{len(x0)} 笔）。'
             f'只比较同样按 {unit} 收费的记录' + (f'；另外 {other} 笔用其他单位收费，没有算进来' if other else '') + '。')
    return {'title': _t(question, 'Cheapest supplier', '最便宜的供应商') + ' · ' + key.upper(), 'answer': ans, 'plusTable': table}


def answer(question, records):
    """A full answer for the question types above, else None (the general engine answers)."""
    for fn in (_per_km, _top_projects, _invoice_count, _cheapest):
        try:
            out = fn(question, records)
        except Exception:  # noqa: BLE001 — never break Ask AI; the general engine still answers
            out = None
        if out:
            recs = out.pop('records', [])
            out.update(intent='plus', engine='local', recordCount=len(recs) or sum(1 for _ in out.get('plusTable', {}).get('rows', [])),
                       sources=[{k: r.get(k) for k in ('id', 'description', 'shipment', 'supplier', 'code', 'netRM', 'grossRM', 'sstRM', 'invoiceRef',
                                                         'invoiceDate', 'sourceDocument', 'sourcePages')} for r in recs[:40]],
                       language='zh' if zh(question) else 'en')
            return out
    return None


def zh_lead(question, local):
    """One Chinese sentence in front of a general answer to a Chinese question."""
    if not zh(question) or not isinstance(local, dict):
        return local
    n = local.get('recordCount') or 0
    act = local.get('actual') or {}
    amt = act.get('net') if isinstance(act, dict) else None
    amt = amt if isinstance(amt, (int, float)) else (act.get('amount') if isinstance(act, dict) else None)
    lead = f'共找到 {n} 笔费用' + (f'，实际 NET 合计 {_rm(amt)}' if isinstance(amt, (int, float)) else '') + '。' if n else '没有找到符合的费用记录。'
    local = dict(local)
    local['answer'] = lead + ' ' + str(local.get('answer') or '')
    return local


# ── 1C99: a question in Chinese or Malay, put into the English words the built-in answers know (answers are in English) ──
_WORDS = (
    # 1D78: how to do it, not what was done
    ('怎么退回', ' how to send back '), ('怎么批准', ' how to approve '), ('怎么审批', ' how to approve '), ('怎么做', ' how to make '), ('怎样退回', ' how to send back '), ('怎样批准', ' how to approve '), ('怎样审批', ' how to approve '), ('怎样做', ' how to make '), ('如何退回', ' how to send back '), ('如何批准', ' how to approve '), ('如何审批', ' how to approve '), ('如何做', ' how to make '),
    ('误删', ' deleted by mistake '), ('不小心', ' by mistake '), ('预算', ' budget '), ('设备', ' equipment '), ('设定', ' set '), ('设置', ' set '), ('开始', ' start '), ('打开', ' open '), ('比较', ' compare '), ('对比', ' compare '), ('检查', ' check '),
    ('是什么意思', ' meaning'), ('什么意思', ' meaning'), ('什么是', 'what is '), ('是什么', ' meaning'), ('有什么区别', ' difference '), ('有什么不同', ' difference '), ('的区别', ' difference '), ('区别', ' difference '),
    ('这个月', ' this month '), ('本月', ' this month '), ('上个月', ' last month '), ('今年', ' this year '), ('去年', ' last year '), ('这个星期', ' this week '), ('这星期', ' this week '), ('这周', ' this week '), ('本周', ' this week '),
    ('上个星期', ' last week '), ('上星期', ' last week '), ('上周', ' last week '), ('下周', ' next week '), ('今天', ' today '), ('昨天', ' yesterday '), ('明天', ' tomorrow '),
    ('有什么要做的', ' what is waiting for me '), ('有什么要做', ' what is waiting for me '), ('要做什么', ' what is waiting for me '), ('等我', ' waiting for me '), ('我的', ' my '),
    ('怎么样', ' status '), ('怎样', 'how to '), ('怎么', 'how to '), ('如何', 'how to '), ('为什么', ' why '), ('哪里', ' where '), ('哪些', ' which '), ('哪个', ' which '), ('哪一家', ' which supplier '), ('哪家', ' which supplier '),
    ('有多少', ' how many '), ('几个', ' how many '), ('几张', ' how many '), ('多少钱', ' total cost '), ('多少费用', ' total cost '), ('多少', ' how much '), ('谁', ' who '),
    ('还没批准', ' not approved '), ('还没有批准', ' not approved '), ('没批准', ' not approved '), ('未批准', ' not approved '), ('等批准', ' waiting for approval '), ('待批准', ' waiting for approval '), ('等待批准', ' waiting for approval '),
    ('还没审核', ' not approved '), ('待审核', ' waiting for approval '), ('还没签', ' not signed '), ('没签', ' not signed '), ('未签', ' not signed '), ('退回', ' returned '), ('批准', ' approved '), ('审批', ' approval '), ('审核', ' review '),
    ('装箱单', ' packing list '), ('包装单', ' packing list '), ('工作单', ' work order '), ('工单', ' work order '), ('报价单', ' quotation '), ('报价', ' quotation '), ('发票', ' invoice '), ('送货单', ' delivery order '), ('送货', ' delivery '),
    ('交货', ' delivery '), ('供应商', ' supplier '), ('最便宜', ' cheapest '), ('便宜', ' cheapest '), ('最贵', ' highest cost '), ('最新', ' latest '), ('最近', ' latest '), ('最后', ' last '), ('最重', ' heaviest '), ('重量', ' weight '), ('体积', ' cbm '),
    ('新增', ' create '), ('新建', ' create '), ('创建', ' create '), ('建立', ' create '), ('添加', ' add '), ('加一个', ' add '), ('上传', ' upload '), ('导入', ' import '), ('扫描', ' scan '), ('扫', ' scan '), ('导出', ' export '), ('打印', ' print '),
    ('删除', ' delete '), ('修改', ' change '), ('更改', ' change '), ('改', ' change '), ('开', ' open '), ('设', ' set '), ('复制', ' duplicate '), ('合并', ' combine '), ('发送', ' send '), ('发给', ' send to '), ('忘记', ' forgot '), ('密码', ' password '), ('用户', ' user '), ('账号', ' account '),
    ('项目', ' project '), ('费用', ' fee '), ('花了', ' spent '), ('成本', ' cost '), ('价格', ' price '), ('价钱', ' price '), ('货柜', ' container '), ('集装箱', ' container '), ('尺寸', ' size '), ('大小', ' size '), ('罗里', ' lorry '), ('卡车', ' lorry '),
    ('司机', ' driver '), ('照片', ' photos '), ('图片', ' photos '), ('经理', ' manager '), ('包裹', ' packages '), ('箱子', ' crates '), ('海运', ' ocean freight '), ('运输', ' transport '), ('列出', ' list '), ('显示', ' show '), ('找', ' find '), ('查', ' find '),
    ('你好', 'hello '), ('您好', 'hello '), ('谢谢', 'thanks '), ('帮助', 'help '), ('全部', ' all '), ('所有', ' all '), ('没有', ' no '), ('缺', ' missing '), ('和', ' and '), ('跟', ' and '), ('从', ' from '), ('到', ' to '),
)
_MALAY = ((r'\bapa (?:itu|maksud)\b', 'what is'), (r'\bmaksud\b', 'meaning of'), (r'\bmacam ?mana(?: nak)?\b|\bbagaimana\b', 'how to'), (r'\bberapa kos\b|\bberapa harga\b', 'total cost of'), (r'\bberapa banyak\b', 'how many'),
          (r'\bbulan lepas\b', 'last month'), (r'\bbulan ini\b', 'this month'), (r'\bminggu ini\b', 'this week'), (r'\bhari ini\b', 'today'), (r'\btunjuk(?:kan)?\b', 'show'), (r'\bsenarai\b', 'list'), (r'\bpembekal\b', 'supplier'),
          (r'\binvois\b', 'invoice'), (r'\bsebut ?harga\b', 'quotation'), (r'\bpenghantaran\b', 'delivery'), (r'\bterkini\b', 'latest'), (r'\bpaling murah\b', 'cheapest'), (r'\bbelum (?:di)?lulus(?:kan)?\b', 'not approved'), (r'\btambah\b', 'add'), (r'\bbuat\b', 'create'),
          (r'\blupa kata ?laluan\b', 'forgot password'), (r'\bkata ?laluan\b', 'password'), (r'\bkos\b', 'cost'), (r'\bharga\b', 'price'), (r'\blori\b', 'lorry'))


def to_english(question):
    """The question with its Chinese / Malay question words in English; names, numbers and everything else stay."""
    q = str(question or '')
    if zh(q):
        for a, b in _WORDS:
            q = q.replace(a, b)
        q = q.translate({ord(a): b for a, b in zip('？。，！、：（）', '?.,!,:()')})
        q = CJK.sub(' ', q)
    for a, b in _MALAY:
        q = re.sub(a, b, q, flags=re.I)
    q = re.sub(r'\s+', ' ', q).strip()
    return q or str(question or '')
