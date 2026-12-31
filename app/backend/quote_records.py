"""1C52 · Quote records — a supplier's rates for one From → To route, kept to build comparisons.

The user writes the supplier name, the From and To (picked from the place suggestions, as in a request — 1C53: there is
no master list of routes any more) and scans the supplier's quotation; the rates read from it (one line per vehicle:
"20T 40ft", "40HC container", "50T crane" …, rate and unit)
are checked and saved as a quote record. A request for that route then compares every supplier that has a valid
quote record for it — trips × vehicles × rate — and the quotation is made from that comparison.

A record stays usable until its validity date; it can be withdrawn (kept, no longer offered) and reviewed by anyone
with the Review right. Nothing of the supplier's file is changed; its fingerprint (sha) is kept to show where it came
from.
"""
import datetime
import functools
import json
import math
import re
import uuid

import audit_actor
import db_backend as db
import once
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
TABLE = '''CREATE TABLE IF NOT EXISTS bm_quote_records (id TEXT PRIMARY KEY, payload TEXT NOT NULL,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL)'''
MAX_LINES = 80
_READY = set()


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def _today():
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)).date().isoformat()


def _clean(v, n=200):
    return re.sub(r'\s+', ' ', str(v or '')).strip()[:n]


def _key(v):
    return re.sub(r'[^A-Z0-9]', '', str(v or '').upper())


def _date(v):
    v = _clean(v, 10)
    if v and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', v):
        raise ValueError('Dates must be YYYY-MM-DD')
    return v


def _geo(v, name=''):
    """A place picked from the suggestions: {lat, lon, name, area, kind} — anything else is dropped."""
    if not isinstance(v, dict):
        return None
    try:
        lat, lon = float(v.get('lat')), float(v.get('lon'))
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return {'lat': round(lat, 6), 'lon': round(lon, 6), 'name': _clean(v.get('name') or name, 200),
            **{k: _clean(v.get(k), 120) for k in ('area', 'kind') if _clean(v.get(k), 120)}}


def _km(a, b):
    r = math.radians
    h = math.sin(r(b['lat'] - a['lat']) / 2) ** 2 + math.cos(r(a['lat'])) * math.cos(r(b['lat'])) * math.sin(r(b['lon'] - a['lon']) / 2) ** 2
    return 12742 * math.asin(min(1.0, math.sqrt(h)))


# 1D19 · one place written two ways ("Shanghai" / "Shanghai, China", "Penang" / "Port of Penang", the company's name and
# its town) is one place — quote_records.js placeKey keeps the same rules, so the page, a lorry request and a job agree
_AREA = re.compile(r'(?:malaysia|(east|west|peninsular) malaysia|sarawak|sabah|labuan|selangor( darul ehsan)?|'
                   r'johor( darul takzim)?|perak|pahang|kedah|perlis|kelantan|terengganu|melaka|malacca|negeri sembilan|'
                   r'penang|pulau pinang|kuala lumpur|wilayah persekutuan|china|prc|p r china|indonesia|singapore|thailand|'
                   r'vietnam|viet nam|japan|(south )?korea|india|taiwan|hong kong|philippines|brunei|cambodia|myanmar|'
                   r'bangladesh|sri lanka|pakistan|germany|italy|netherlands|holland|belgium|france|spain|united kingdom|uk|'
                   r'england|turkey|usa|united states|australia|new zealand|uae|united arab emirates|denmark|sweden|finland|'
                   r'norway|poland|austria|switzerland)', re.I)
_ITS_OWN = re.compile(r'\b(BOILER ?MECH|ENGINEERING|HOLDINGS|FACTORY|WAREHOUSE|OFFICE|HQ|SUBANG|JAYA|HICOM|LOT|JALAN|TAMAN|PERINDUSTRIAN|INDUSTRIAL|PARK|\d+[A-Z]?)\b', re.A)
HOME_KEY = 'BOILERMECHSUBANG'


@functools.lru_cache(maxsize=20000)
def place_key(v):
    raw = str(v or '')
    parts = [re.sub(r'[.\s]+', ' ', x).strip() for x in re.split(r'[,;]+', re.sub(r'\([^)]*\)', ' ', raw))]
    parts = [x for x in parts if x]
    while len(parts) > 1 and _AREA.fullmatch(parts[-1]):
        parts.pop()
    t = re.sub(r'\s+', ' ', re.sub(r'\b(SDN|BHD|BERHAD)\b', ' ', ' '.join(parts).upper(), flags=re.A)).strip()
    if re.fullmatch(r'SUBANG( JAYA)?', t) or (re.search(r'\bBOILER ?MECH\b', t, re.A) and not re.search(r'\bPT\b|INDONESIA', raw.upper(), re.A)
                                              and not _key(_ITS_OWN.sub(' ', t))):
        return HOME_KEY   # its yard in another town is another place
    return _key(re.sub(r'^(\S.*?\S) (SEA ?)?PORT$', r'\1', re.sub(r'^PORT OF ', '', t)))


NEAR_KM = 3.0   # two map points this close are the same pick-up / drop-off place


def same_place(text_a, geo_a, text_b, geo_b, key=place_key):
    """The same place: the same name (place_key: any capitals, spaces or punctuation, a country after it, "Port of") or,
    when both were picked from the suggestions, map points within NEAR_KM."""
    if key(text_a) and key(text_a) == key(text_b):
        return True
    a, b = _geo(geo_a), _geo(geo_b)
    return bool(a and b and _km(a, b) <= NEAR_KM)


def _conn():
    c = db.connect(DB, timeout=20)
    if str(DB) not in _READY:
        c.execute(TABLE)
        c.commit()
        _READY.add(str(DB))
    return c


# 1C85 · a supplier quotation as forwarders write it: fees under their headings (ocean freight, origin / destination
# charges, delivery …), each a rate per unit (per CBM, per W/M — the bigger of CBM and tonnes —, per B/L, per shipment,
# per trip …), a minimum, the currency (and its exchange rate), whether SST is charged on it, and whether it is charged
# always, only if incurred, at cost / as per receipt, or to be advised — and alternatives (normal or tailgate truck).
UNITS = {'CBM': ('CBM', 'M3', 'M³', 'CUBIC METER', 'CUBIC METRE'), 'W/M': ('W/M', 'WM', 'RT', 'FRT', 'M3/MT', 'M3/TON', 'CBM/MT', 'M3/TONNE', 'REVENUE TON'),
         'KG': ('KG', 'KGS', 'KILO'), 'TON': ('TON', 'TONS', 'TONNE', 'TONNES', 'MT'), 'BL': ('BL', 'B/L', 'BILL', 'BOL'),
         'SET': ('SET', 'SETS'), 'SHPT': ('SHPT', 'SHIPMENT', 'SHIPMENTS', 'JOB', 'CONSIGNMENT', 'SHIPME'), 'TRIP': ('TRIP', 'TRIPS', 'TRP'),
         'CONT': ('CONT', 'CNTR', 'CNTRS', 'CTNR', 'CTR', 'CONTAINER', 'CONTAINERS', 'BOX'), 'DAY': ('DAY', 'DAYS'), 'HOUR': ('HOUR', 'HOURS', 'HR', 'HRS'),
         'LOT': ('LOT', 'LS', 'LUMP SUM', 'LUMPSUM'), 'UNIT': ('UNIT', 'UNITS', 'NOS', 'PCS', 'PC', 'PCE'), 'TXN': ('TXN', 'TRANSACTION', 'TRANSA'), '%': ('%', 'PERCENT')}
_UNIT = {w: k for k, ws in UNITS.items() for w in ws}
COND = ('', 'if', 'cost', 'tba', 'incl')  # always · only if incurred · at cost / as per receipt · to be advised · included / free
# 1C87 · the kind of a fee (quote_kinds.py), what a percentage is of, and where a charge was found
KINDS = ('freight', 'port', 'docs', 'haul', 'other')
PCT_OF = ('freight', 'all', 'value')     # % of the freight · of all the other fees · of the cargo value (not counted)
# 1D22 · what a fee is for on a paper with prices for LCL and for containers of several sizes (the loads of quote_record_calc.js)
LOADS = {'ALL', 'LCL', '20FT', '40FT', '40HC', '45HC', '20OT', '40OT', '20FR', '40FR', '20RF', '40RF'}
DISCOUNT = re.compile(r'\b(?:discount|rebate|less|deduct\w*|potongan|diskaun|rebat|special\s+price\s+adjustment)\b', re.I)
MODES = ('', 'LCL', 'FCL', 'Land', 'Air', 'Conventional', 'Courier', 'Other')
DIRECTIONS = ('', 'Export', 'Import', 'Domestic')


def unit(v):
    u = re.sub(r'^PER\s+|^/\s*', '', _clean(v, 40).upper()).strip()
    return _UNIT.get(u, u[:20] or 'TRIP')


def _num(v, what, lo=0.0, hi=10_000_000, to=4):
    if v in (None, ''):
        return None
    try:
        x = round(float(str(v).replace(',', '').replace('RM', '').replace('MYR', '').strip()), to)
    except (TypeError, ValueError):
        raise ValueError(f'{what}: "{_clean(v, 20)}" is not a number')
    if not lo <= x < hi:
        raise ValueError(f'{what}: out of range')
    return x


def _lines(items):
    out = []
    for x in (items or [])[:MAX_LINES + 1]:
        if not isinstance(x, dict):
            continue
        typ = _clean(x.get('type'), 200)
        cond = x.get('cond') if x.get('cond') in COND else ''
        try:
            rate = round(float(str(x.get('rate')).replace(',', '')), 4)   # 1C92: a rate such as RM 0.125 per kg is kept (it became 0.12)
        except (TypeError, ValueError):
            rate = None
        if not typ and rate is None:
            continue
        if not typ:
            raise ValueError('Every rate needs its description, e.g. "Ocean freight" or "20T 40ft"')
        # 1C87: a discount or rebate is a deduction (a minus rate); any other fee has a positive rate
        if rate is not None and rate < 0 and not DISCOUNT.search(typ):
            raise ValueError(f'The rate of "{typ}" must be a positive amount — a discount is a fee named “Discount” with a minus rate')
        cur = _clean(x.get('currency'), 3).upper()
        most = 10_000_000 if cur in ('', 'MYR') else 1_000_000_000_000        # 1D41: "RP 40 juta per B/L" is forty million
        if rate is not None and not -most < rate < most:
            raise ValueError(f'The rate of "{typ}" is out of range')
        if (rate is None or rate == 0) and not cond:
            raise ValueError(f'The rate of "{typ}": write it — or mark the line "Included", "At cost", "If incurred" or "To be advised"')
        line = {'type': typ, 'rate': rate, 'uom': unit(x.get('uom')), 'note': _clean(x.get('note'), 200)}
        if re.fullmatch(r'[\d\s.,]+', line['uom']):             # 1D21: a number there is a slip, and the rate could never be compared
            raise ValueError(f'"{typ}" is per what? The unit is “{line["uom"]}”: write e.g. trip, container or CBM')
        # 1C85: the rest only when said (older records keep their three fields)
        sec = _clean(x.get('section'), 60)
        if sec:
            line['section'] = sec
        mn = _num(x.get('min'), f'The minimum of "{typ}"', 0, most)
        if mn:
            line['min'] = mn
        if cur and cur != 'MYR':
            line['currency'] = cur
            fx = _num(x.get('fx'), f'The exchange rate of "{typ}"', 0, 100000, 12)     # 1D41: 1 IDR is RM 0.00027
            if fx:
                line['fx'] = fx
        if x.get('sst') in (True, 'true', 1, '1', 'yes'):
            line['sst'] = True
        if cond:
            line['cond'] = cond
        if x.get('alt') in (True, 'true', 1, '1', 'yes'):
            line['alt'] = True
        # 1C87 · what quotations say without a line of their own: the kind of the fee (when set — else it follows the
        # name), the quantity priced ("2 x 40HC", "3 trips"), the fees this price includes, a percentage of what, and a
        # charge found in the terms rather than in the table of fees
        if x.get('kind') in KINDS:
            line['kind'] = x['kind']
        q = _num(x.get('qty'), f'The quantity of "{typ}"', 0, 100_000)
        if q and line['uom'] != '%' and (q != 1 or line['uom'] in ('CBM', 'W/M', 'KG', 'TON')):   # 1D25: per CBM or kg too (else the cargo)
            line['qty'] = q
        incl = _names(x.get('incl'), 16, 60)
        if incl:
            line['incl'] = incl
        if line['uom'] == '%':
            line['pctOf'] = x.get('pctOf') if x.get('pctOf') in PCT_OF else 'freight'
        if x.get('from') == 'terms':
            line['from'] = 'terms'
        if x.get('load') in LOADS:                                # 1D22: set in the form; else it follows the fee's name
            line['load'] = x['load']
        out.append(line)
    if len(out) > MAX_LINES:
        raise ValueError(f'At most {MAX_LINES} lines on one quote record')
    if not out:
        raise ValueError('Add at least one rate — what it is (e.g. Ocean freight, 20T 40ft) and its price')
    return out


def _names(v, most, size):
    """A list of short names — given as a list, or as one text with commas / semicolons / new lines."""
    items = v if isinstance(v, (list, tuple)) else re.split(r'[,;\n]+', str(v or ''))
    out = []
    for x in items:
        x = _clean(x, size)
        if x and x.lower() not in (y.lower() for y in out):
            out.append(x)
    return out[:most]


def _shipment(data):
    """1C85 · what the quotation is for: the mode and the direction, the term, the ports, who receives it, the cargo it
    was quoted for, and the supplier's own total (to check the reading against)."""
    mode = data.get('mode') if data.get('mode') in MODES else ''
    direction = data.get('direction') if data.get('direction') in DIRECTIONS else ''
    cg = data.get('cargo') if isinstance(data.get('cargo'), dict) else {}
    cargo = {k: v for k, v in (('pkgs', _clean(cg.get('pkgs'), 40)), ('kg', _num(cg.get('kg'), 'Cargo weight (kg)', 0, 10_000_000)),
                                ('cbm', _num(cg.get('cbm'), 'Cargo volume (CBM)', 0, 100_000)), ('text', _clean(cg.get('text'), 200))) if v not in (None, '')}
    qt = data.get('quotedTotal') if isinstance(data.get('quotedTotal'), dict) else {}
    quoted = {k: v for k, v in (('before', _num(qt.get('before'), 'Their total before SST')), ('sst', _num(qt.get('sst'), 'Their SST')),
                                ('total', _num(qt.get('total'), 'Their total'))) if v is not None}
    out = {'mode': mode, 'direction': direction, 'term': _clean(data.get('term'), 40), 'pol': _clean(data.get('pol'), 80), 'pod': _clean(data.get('pod'), 80),
           'consignee': _clean(data.get('consignee'), 160), 'contact': _clean(data.get('contact'), 120), 'validityNote': _clean(data.get('validityNote'), 160),
           'payment': _clean(data.get('payment'), 60), 'terms': re.sub(r'[ \t]+', ' ', str(data.get('terms') or '')).strip()[:3000]}
    out = {k: v for k, v in out.items() if v}
    ex = _names(data.get('excludes'), 20, 80)     # 1C87: what the quotation says it does not include
    if ex:
        out['excludes'] = ex
    if cargo:
        out['cargo'] = cargo
    if quoted:
        out['quotedTotal'] = quoted
    return out


def _hidden(items, n):
    """1D41 · the fees put away for now ("Hide"): kept with the quotation, in no total, no comparison and no job. 'at' is the place among all its
    fees they come back to."""
    out = []
    for x in (items or [])[:MAX_LINES]:
        if isinstance(x, dict):
            line = _lines([x])[0]
            at = x.get('at')
            line['at'] = max(0, min(int(at), n + len(items))) if isinstance(at, (int, float)) and not isinstance(at, bool) else n + len(out)
            out.append(line)
    return sorted(out, key=lambda l: l['at'])


def together(rec):
    """All the fees of a quotation in their own order: [(line, hidden?)]."""
    out = [(l, False) for l in rec.get('lines') or []]
    for h in rec.get('hiddenLines') or []:
        out.insert(min(h.get('at', len(out)), len(out)), ({k: v for k, v in h.items() if k != 'at'}, True))
    return out


def _still_priced(lines):
    return any(not l.get('cond') and (l.get('rate') or 0) > 0 or l.get('cond') == 'tba' for l in lines)


def _take_out(rec, places, words):
    """Fees leave a quotation and stay under it (replacedLines), to put back. places: where they stand among all its fees, the hidden ones too. words(line): who, when, by what.
    Its own written total no longer fits what is left: it waits in quotedWas and comes back with the last fee put back."""
    L = together(rec)
    gone = [{**L[i][0], 'at': i, **({'hid': True} if L[i][1] else {}), **words(L[i][0])} for i in places]
    _set_fees(rec, [x for i, x in enumerate(L) if i not in places])
    rec['replacedLines'] = (gone + [x for x in rec.get('replacedLines') or [] if isinstance(x, dict)])[:MAX_LINES]
    if rec.get('quotedTotal'):
        rec['quotedWas'] = rec.pop('quotedTotal')
    return gone


def _set_fees(rec, L):
    rec['lines'] = [l for l, h in L if not h]
    rec['hiddenLines'] = [{**l, 'at': i} for i, (l, h) in enumerate(L) if h]
    if not rec['hiddenLines']:
        rec.pop('hiddenLines')


def drop_fees(rec_id, ats, rev, actor):
    """1D57 (asked): a fee that should have been replaced, or is wrong, is deleted from its quotation. It stands under the fees with who and when, to put back."""
    def go(rec):
        if _rev(rev) != _rev(rec.get('rev')):
            raise Conflict('This quotation was changed meanwhile. Look at it again', _conflict_info({**rec, 'id': rec_id}))
        L, want = together(rec), sorted({a for a in ats or [] if isinstance(a, int) and not isinstance(a, bool)})
        if not want or want[0] < 0 or want[-1] >= len(L):
            raise ValueError('That fee is not in this quotation any more')
        if not _still_priced([l for i, (l, h) in enumerate(L) if i not in want and not h]):
            raise ValueError('This is the last price of the quotation. Delete the quotation itself instead')
        now, who = _now(), audit_actor.actor_name(actor)
        _take_out(rec, want, lambda l: {'deleted': True, 'when': now, 'who': who})
        rec.update({'rev': max(1, _rev(rec.get('rev')) + 1), 'revAt': now, 'revBy': who})
    return _update(rec_id, actor, go, 'DELETE_FEE')


def _supersede(c, picks, new_id, new, actor, now):
    """1D55 (asked): the new quotation replaces only some prices of an older one ("Low loader RM 3,300.00" by RM 3,150.00). The old price leaves its quotation and stays
    under it as replaced; the other prices of that quotation go on. A quotation with no price left is withdrawn whole. picks: [{id, rev, at: [the places of the fees]}]"""
    done, number, new_lines = [], new.get('recordNo'), new.get('lines') or []
    for p in (picks if isinstance(picks, list) else [])[:20]:
        old_id, at = str((p or {}).get('id') or ''), sorted({int(a) for a in (p or {}).get('at') or [] if isinstance(a, int) and not isinstance(a, bool)})
        if not old_id or not at or old_id == new_id:
            continue
        row = c.execute('SELECT payload FROM bm_quote_records WHERE id=?', (old_id,)).fetchone()
        if not row:
            raise KeyError('The old quotation is not there any more. Look at the list again')
        rec = json.loads(row[0])
        lines = rec.get('lines') or []
        if _rev(p.get('rev')) != _rev(rec.get('rev')) or at[-1] >= len(lines) or at[0] < 0:
            raise Conflict(f'{rec.get("recordNo")} was changed meanwhile. Nothing was saved. Look at its prices again', _conflict_info({**rec, 'id': old_id}))
        who = audit_actor.actor_name(actor)
        shown = [i for i, (_, h) in enumerate(together(rec)) if not h]      # the page counts the fees it shows; the hidden ones stand between them
        gone = [{**lines[i], 'at': i, 'byNo': number, 'byId': new_id, 'when': now, 'who': who, 'now': _same_fee(lines[i], new_lines)} for i in at]
        left = [l for i, l in enumerate(lines) if i not in at]
        if _still_priced(left):
            gone = _take_out(rec, [shown[i] for i in at], lambda l: {'byNo': number, 'byId': new_id, 'when': now, 'who': who, 'now': _same_fee(l, new_lines)})
        else:                                                   # nothing to charge is left: the quotation as it was, out of use
            rec.update({'withdrawn': True, 'withdrawnAt': now, 'replacedByNo': number, 'replacedById': new_id})
        rec.update({'updatedBy': who, 'rev': max(1, _rev(rec.get('rev')) + 1), 'revAt': now, 'revBy': who})
        c.execute('UPDATE bm_quote_records SET payload=?,updated_at=? WHERE id=?', (json.dumps(rec, ensure_ascii=False), now, old_id))
        audit_actor.log_event(c, 'quote_record', old_id, 'SUPERSEDE', actor, detail={'recordNo': rec.get('recordNo'), 'by': number, 'fees': [str(g.get('type') or '')[:80] for g in gone]})
        # for the bell and the e-mail: what changed, said as for a whole quotation that is replaced
        ch = [{'type': g.get('type'), 'unit': g.get('uom') or 'TRIP', 'old': g.get('rate'), 'new': g['now'], 'diff': round(g['now'] - g['rate'], 2) if g['now'] is not None and g.get('rate') else None,
               'pct': round((g['now'] - g['rate']) / g['rate'] * 100, 1) if g['now'] is not None and g.get('rate') else None,
               'dir': 'gone' if g['now'] is None else 'up' if g['now'] > (g.get('rate') or 0) else 'down' if g['now'] < (g.get('rate') or 0) else 'same'} for g in gone]
        done.append({**new, 'id': old_id, 'recordNo': rec.get('recordNo'), 'withdrawn': bool(rec.get('withdrawn')), 'history': [{**{k: rec.get(k) for k in ('quoteRef', 'validFrom', 'validUntil')},
                     'reason': f'A newer quotation was scanned: {number}' + (f', {new["quoteRef"]}' if new.get('quoteRef') else ''), 'changes': ch}]})
    return done


def _same_fee(old, new_lines):
    """The new price of a fee that is replaced, for the words under it; None when the new quotation has none."""
    import quote_loads
    v = quote_loads.vehicle_of(old)
    for l in new_lines or []:
        if (l.get('rate') or 0) > 0 and not l.get('cond') and (_key(l.get('type')) == _key(old.get('type')) or v and quote_loads.one_lorry(quote_loads.facts_of(l.get('type')), quote_loads.facts_of(old.get('type')))):
            return l['rate']
    return None


def put_back(rec_id, at, rev, actor):
    """1D55 · a replaced price goes back into its quotation."""
    def go(rec):
        L = [x for x in rec.get('replacedLines') or [] if isinstance(x, dict)]
        if _rev(rev) != _rev(rec.get('rev')) or not isinstance(at, int) or not 0 <= at < len(L):
            raise Conflict('This quotation was changed meanwhile. Look at it again', _conflict_info({**rec, 'id': rec_id}))
        x = L.pop(at)
        F = together(rec)
        F.insert(min(int(x.get('at') or 0), len(F)), ({k: v for k, v in x.items() if k not in ('at', 'byNo', 'byId', 'when', 'who', 'now', 'deleted', 'hid')}, bool(x.get('hid'))))
        _set_fees(rec, F)
        rec['replacedLines'] = L
        if not L:
            rec.pop('replacedLines')
            if rec.get('quotedWas') and not rec.get('quotedTotal'):
                rec['quotedTotal'] = rec['quotedWas']
            rec.pop('quotedWas', None)
        rec.update({'rev': max(1, _rev(rec.get('rev')) + 1), 'revAt': _now(), 'revBy': audit_actor.actor_name(actor)})
    return _update(rec_id, actor, go, 'PUTBACK')


KEEP_DELETED = 2      # 1D65 (asked): days a deleted quotation can be put back; then it is gone by itself


def _gone_since():
    return (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=KEEP_DELETED)).isoformat()


def deleted(limit=100):
    """1D55 (asked): the quotations deleted in the last two days, from the audit log, the newest first. Those merged into another one, put back or deleted for good
    are not listed."""
    out, seen, since = [], set(), _gone_since()
    with _conn() as c:
        there = {r[0] for r in c.execute('SELECT id FROM bm_quote_records').fetchall()} | {r[0] for r in c.execute("SELECT entity_id FROM bm_change_audit WHERE entity_type='quote_record' AND action='PURGE' AND event_at>=?", (since,)).fetchall()}
        rows = c.execute("SELECT entity_id, event_at, actor_name, before_json, detail_json FROM bm_change_audit WHERE entity_type='quote_record' AND action='DELETE' AND event_at>=? ORDER BY id DESC LIMIT 400", (since,)).fetchall()
    for i, at, who, before, detail in rows:
        if i in there or i in seen or not before:
            continue
        seen.add(i)
        try:
            rec, d = json.loads(before), json.loads(detail or '{}')
        except ValueError:
            continue
        if not isinstance(rec, dict) or not rec.get('lines') or d.get('mergedInto'):
            continue
        out.append({'id': i, 'deletedAt': at, 'deletedBy': who, 'until': (datetime.datetime.fromisoformat(str(at).replace('Z', '+00:00')) + datetime.timedelta(days=KEEP_DELETED)).isoformat(), **{k: rec.get(k) for k in ('recordNo', 'supplier', 'origin', 'destination', 'project', 'quoteRef', 'quoteDate', 'validUntil', 'mode', 'direction')},
                    'lines': [{k: l.get(k) for k in ('type', 'rate', 'currency', 'uom', 'cond', 'alt')} for l in rec['lines'] if isinstance(l, dict)]})
        if len(out) >= limit:
            break
    return out


def purge(ids, actor):
    """1D65 (asked) · deleted for good, before the two days are over: not listed and not put back any more. Only what is in the list of the deleted ones."""
    if str((actor or {}).get('role') or '').lower() not in ('admin', 'manager', 'coo'):
        raise PermissionError('Only a manager, the COO or an administrator can delete a quote record')
    there = {x['id']: x for x in deleted(400)}
    ids = [i for i in dict.fromkeys(str(i) for i in (ids if isinstance(ids, list) else [])) if i in there]
    with _conn() as c:
        for i in ids:
            audit_actor.log_event(c, 'quote_record', i, 'PURGE', actor, detail={'recordNo': there[i].get('recordNo'), 'supplier': there[i].get('supplier')})
        c.commit()
    return {'purged': ids}


def undelete(rec_id, actor):
    """1D55 (asked: deleted by mistake) · a deleted quotation is there again as it was, with its number (a new one when the old is taken) and its document."""
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        if c.execute('SELECT 1 FROM bm_quote_records WHERE id=?', (rec_id,)).fetchone():
            c.rollback()
            return get(rec_id)                                  # clicked twice: it is there
        row = c.execute("SELECT before_json, detail_json, event_at, id FROM bm_change_audit WHERE entity_type='quote_record' AND action='DELETE' AND entity_id=? ORDER BY id DESC LIMIT 1", (rec_id,)).fetchone()
        if row and (str(row[2]) < _gone_since() or c.execute("SELECT 1 FROM bm_change_audit WHERE entity_type='quote_record' AND action='PURGE' AND entity_id=? AND id>?", (rec_id, row[3])).fetchone()):
            row = None                                          # 1D65: two days are over, or it was deleted for good
        rec = json.loads(row[0]) if row and row[0] else None
        if not isinstance(rec, dict) or not rec.get('lines'):
            c.rollback()
            raise KeyError('This quotation cannot be brought back. Scan it again')
        detail, now, who = json.loads(row[1] or '{}'), _now(), audit_actor.actor_name(actor)
        all_ = _all(c)
        if not rec.get('recordNo') or any(x.get('recordNo') == rec['recordNo'] for x in all_):
            rec['recordNo'] = next_number(all_)
        for k in ('id', 'updatedAt', 'state', 'files'):
            rec.pop(k, None)
        rec.update({'updatedBy': who, 'rev': max(1, _rev(rec.get('rev')) + 1), 'revAt': now, 'revBy': who})
        c.execute('INSERT INTO bm_quote_records(id,payload,created_at,updated_at) VALUES(?,?,?,?)', (rec_id, json.dumps(rec, ensure_ascii=False), rec.get('createdAt') or now, now))
        audit_actor.log_event(c, 'quote_record', rec_id, 'UNDELETE', actor, detail={'recordNo': rec['recordNo'], 'supplier': rec.get('supplier')})
        c.commit()
    import quote_documents
    quote_documents.back('record', rec_id, detail.get('files') or [], rec.get('source') or {}, actor)
    return get(rec_id)


NEED_PROJECT = 'Write the project number, e.g. PB0923. A job with the same number finds this quotation'


def hide(rec_id, ats, hidden, rev, actor):
    """Fees put away, or shown again. ats: their places among all the fees; 'all' shows every one again."""
    def go(rec):
        if rev is not None and _rev(rev) != _rev(rec.get('rev')):
            raise Conflict('Someone else changed this quote record while you had it open. Look at it again first.', _conflict_info(rec))
        L = together(rec)
        want = set(range(len(L))) if ats == 'all' else {int(a) for a in ats}
        if not want or not all(0 <= a < len(L) for a in want):
            raise ValueError('That fee is not in this quotation any more')
        L = [(l, hidden if i in want else was) for i, (l, was) in enumerate(L)]
        if not any(not h for _, h in L):
            raise ValueError('One fee has to stay. Withdraw the quotation instead if you do not need any of it')
        rec['lines'] = [l for l, h in L if not h]
        rec['hiddenLines'] = [{**l, 'at': i} for i, (l, h) in enumerate(L) if h]
        if not rec['hiddenLines']:
            rec.pop('hiddenLines')
        rec.update({'rev': _rev(rec.get('rev')) + 1 if _rev(rec.get('rev')) >= 0 else 1, 'revAt': _now(), 'revBy': audit_actor.actor_name(actor)})
    return _update(rec_id, actor, go, 'HIDE_FEE' if hidden else 'SHOW_FEE')


def set_project(rec_id, project, rev, actor):
    """The project number of a quotation saved before one was needed, typed in the list. Nothing else changes."""
    import project_no
    project = project_no.shown(_clean(project, 60))                     # 1D44: pb0958 and PB 0958 are kept as PB0958
    if not project:
        raise ValueError(NEED_PROJECT)

    def go(rec):
        if rev is not None and _rev(rev) != _rev(rec.get('rev')):
            raise Conflict('Someone else changed this quote record while you had it open. Look at it again first.', _conflict_info(rec))
        rec['project'] = project
        rec.update({'rev': _rev(rec.get('rev')) + 1 if _rev(rec.get('rev')) >= 0 else 1, 'revAt': _now(), 'revBy': audit_actor.actor_name(actor)})
    return _update(rec_id, actor, go, 'PROJECT')


MAX_ALSO = 20


def share(ids, project, on, actor):
    """1D65 (asked) · the quotations of an earlier project for another project number too ("PB0999 ships the same way as PB0958"): the other project gets a copy
    of its own, with its own number and the same document. Deleting or changing one does not touch the other. -> the copies.
    on False: a quotation that was made to serve two numbers before (1D49, alsoFor) is not for that number any more."""
    import project_no
    ids = list(dict.fromkeys(str(i) for i in (ids if isinstance(ids, list) else []) if i))[:60]
    nos = [p for p in project_no._pieces(_clean(project, 60)) if len(project_no._code(p)) >= 3 and any(ch.isdigit() for ch in p)]
    if not ids:
        raise ValueError('Choose a quotation first')
    if not nos:
        raise ValueError('Type the project number, e.g. PB0999')
    if len(nos) > MAX_ALSO:
        raise ValueError('Up to %d project numbers at a time' % MAX_ALSO)
    if any(get(i) is None for i in ids):
        raise KeyError('Quote record not found')
    if on:
        return _copies(ids, nos, actor)
    out = []
    for i in ids:
        def go(rec):
            had = [x for x in rec.get('alsoFor') or [] if isinstance(x, str) and not any(project_no.same(n, x) for n in nos)]
            rec.pop('alsoFor', None)
            if had:
                rec['alsoFor'] = had
        out.append(_update(i, actor, go, 'NOT_FOR'))
    return out


NOT_COPIED = ('id', 'updatedAt', 'state', 'future', 'files', 'alsoFor', 'notForJobs', 'apart', 'replacedByNo', 'replacedById', 'savedTab')


def _copies(ids, nos, actor):
    """each quotation once more for each number, all or none. One that is for the number already, or has its copy there, is not copied a second time."""
    import project_no
    import quote_documents
    now, who, made = _now(), audit_actor.actor_name(actor), []
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        rows = _all(c)
        by = {r['id']: r for r in rows}
        for no in nos:
            for i in ids:
                src = by.get(i)
                if src is None:
                    c.rollback()
                    raise KeyError('Quote record not found')
                root = src.get('copyOf') or i
                kin = [src] + [r for r in rows if r['id'] == root or r.get('copyOf') == root]
                if any(project_no.same(no, n) for r in kin if r is src or not r.get('withdrawn') for n in [r.get('project'), *(r.get('alsoFor') or [])] if n):
                    continue
                rec = {k: v for k, v in json.loads(json.dumps(src)).items() if k not in NOT_COPIED}
                new = str(uuid.uuid4())
                rec.update({'recordNo': next_number(rows), 'project': no, 'copyOf': root, 'copiedFrom': {'recordNo': src.get('recordNo'), 'project': src.get('project')},
                            'createdAt': now, 'createdBy': who, 'createdByUserId': (actor or {}).get('id'), 'updatedBy': who, 'rev': 1, 'revAt': now, 'revBy': who})
                c.execute('INSERT INTO bm_quote_records(id,payload,created_at,updated_at) VALUES(?,?,?,?)', (new, json.dumps(rec, ensure_ascii=False), now, now))
                audit_actor.log_event(c, 'quote_record', new, 'COPY', actor, after=rec, detail={'recordNo': rec['recordNo'], 'from': src.get('recordNo'), 'project': no})
                rows.append({**rec, 'id': new})
                made.append((i, new, src.get('source') or {}))
        if not made:
            c.rollback()
            raise ValueError('%s has %s already' % (' and '.join(nos), 'this quotation' if len(ids) == 1 else 'these quotations'))
        c.commit()
    for i, new, source in made:
        quote_documents.back('record', new, quote_documents.of('record', i), source, actor)
    return [get(new) for _, new, _ in made]


def project_plan(project, used=None):
    """1D64 (asked: how do I delete a project?) · what happens to each quotation when a project number is deleted from Quote Data:
    a quotation of this project only is deleted; one that is for another project too stays there, only this number is taken off it.
    -> {'project', 'delete': [...], 'keep': [... 'for': the numbers it stays with], 'jobs': [the jobs of this project, not touched]}"""
    import project_no
    pj = project_no.shown(_clean(project, 60))
    if not project_no.keys(pj):
        raise ValueError('Which project?')
    is_it = lambda n: project_no.same(n, pj)                                   # noqa: E731
    gone, stay, jobs = [], [], {}
    for r in listing():
        own = [p for p in project_no._pieces(r.get('project') or '')]
        also = [x for x in r.get('alsoFor') or [] if isinstance(x, str)]
        took = [u for u in (used or {}).get(r['id']) or [] if u.get('project') and is_it(u['project'])]
        mine = any(is_it(p) for p in own)
        if not (mine or any(is_it(x) for x in also) or took):
            continue
        for u in took:
            jobs[u['job']] = 1
        left = list(dict.fromkeys([p for p in own if not is_it(p)] + [x for x in also if not is_it(x)]))
        row = {'id': r['id'], 'recordNo': r.get('recordNo'), 'supplier': r.get('supplier'), 'rev': _rev(r.get('rev'))}
        if left:
            stay.append({**row, 'for': left, 'jobs': [u['job'] for u in took]})
        else:
            gone.append(row)
    return {'project': pj, 'delete': gone, 'keep': stay, 'jobs': sorted(jobs)}


def delete_project(project, expect, actor, used=None):
    """1D64 · the project number deleted from Quote Data, exactly as the person was shown (expect: the ids to delete); something changed meanwhile: asked again.
    The deleted quotations can be put back, as any other. The jobs are not touched."""
    import project_no
    plan = project_plan(project, used)
    if not plan['delete'] and not plan['keep']:
        raise KeyError('Quote record not found')
    if not isinstance(expect, list) or sorted(str(x) for x in expect) != sorted(x['id'] for x in plan['delete']):
        raise Conflict('The quotations of %s have changed meanwhile. Look at them again first.' % plan['project'], {})
    if plan['delete'] and str((actor or {}).get('role') or '').lower() not in ('admin', 'manager', 'coo'):
        raise PermissionError('Only a manager, the COO or an administrator can delete a quote record')
    for x in plan['keep']:
        def go(rec, x=x):
            rec['project'] = ' & '.join(p for p in project_no._pieces(rec.get('project') or '') if not project_no.same(p, plan['project'])) or x['for'][0]
            also = [n for n in rec.get('alsoFor') or [] if not project_no.same(n, plan['project']) and not project_no.same(n, rec['project'])]
            rec.pop('alsoFor', None)
            if also:
                rec['alsoFor'] = also
            if x['jobs']:                                                       # a job of this project keeps its price, the quotation is not listed under the project for it
                rec['notForJobs'] = list(dict.fromkeys(list(rec.get('notForJobs') or []) + x['jobs']))[:40]
            rec.update({'rev': _rev(rec.get('rev')) + 1 if _rev(rec.get('rev')) >= 0 else 1, 'revAt': _now(), 'revBy': audit_actor.actor_name(actor)})
        _update(x['id'], actor, go, 'NOT_FOR')
    for x in plan['delete']:
        delete(x['id'], actor)
    return {'project': plan['project'], 'deleted': len(plan['delete']), 'kept': len(plan['keep'])}


def _slips(v):
    """1D41 · what the supplier worked out wrong on its paper: [{'type', 'paper', 'right', 'rate', 'say'}]."""
    out = []
    for x in (v if isinstance(v, list) else [])[:8]:
        if isinstance(x, dict) and _clean(x.get('say'), 300):
            out.append({'type': _clean(x.get('type'), 80), 'say': _clean(x['say'], 300),
                        **{k: float(x[k]) for k in ('paper', 'right', 'rate', 'qty') if isinstance(x.get(k), (int, float)) and not isinstance(x[k], bool) and abs(x[k]) < 1e12}})
    return {'slips': out} if out else {}


def _sst_part(data, sst):
    """1D41 · their SST on a part of the price only: {'sstShare', 'sstNote'}."""
    out = {}
    share = _num(data.get('sstShare'), 'The part with SST', 0, 1.000001, 9)
    if sst and share and share < 1:
        out['sstShare'] = share
        note = _clean(data.get('sstNote'), 160)
        if note:
            out['sstNote'] = note
    return out


SHIPMENT_KEYS = ('mode', 'direction', 'term', 'pol', 'pod', 'consignee', 'contact', 'validityNote', 'payment', 'terms', 'cargo', 'quotedTotal', 'excludes')


class Conflict(Exception):
    """1C93: someone else changed the record while it was open — nothing is saved; the page keeps what was typed and
    asks: their version, or mine over it. `info` says which revision is stored now, by whom and when."""
    def __init__(self, message, info):
        super().__init__(message)
        self.info = info


class SavedAlready(Exception):
    """1D44 (asked): the same quotation is in Quote Data already. Nothing is saved; `same`: [{'id', 'recordNo', 'k', 'by', 'at'}]. The person says
    whether it is another one (the page sends it again with 'apart') or not."""
    def __init__(self, same):
        super().__init__('This quotation is saved already as %s. Nothing was saved.' % ', '.join(str(x['recordNo']) for x in same))
        self.same = same


# 1C93: what a person edits on the form — only a change of these makes a new revision (withdrawn / restored, reviews,
# the import's own corrections of reading do not: a page open meanwhile is not told "someone else changed it")
CONTENT_KEYS = ('supplier', 'origin', 'destination', 'originGeo', 'destinationGeo', 'project', 'quoteRef', 'quoteDate',
                'validUntil', 'validFrom', 'currency', 'sstPercent', 'sstShare', 'sstNote', 'slips', 'lines', 'hiddenLines', 'notes') + SHIPMENT_KEYS


def _rev(v):
    """The revision a page read: none yet is 0; anything that is not a whole number never matches."""
    if v in (None, ''):
        return 0
    if isinstance(v, bool):
        return -1
    try:
        return int(v)
    except (TypeError, ValueError):
        return -1


def _conflict_info(old):
    return {'rev': _rev(old.get('rev')), 'by': old.get('revBy') or old.get('updatedBy') or '', 'at': old.get('revAt') or old.get('updatedAt') or ''}


def _all(c):
    out = []
    for i, p, created, updated in c.execute('SELECT id,payload,created_at,updated_at FROM bm_quote_records').fetchall():
        x = json.loads(p)
        x.update({'id': i, 'updatedAt': updated})
        x.setdefault('createdAt', created)
        out.append(x)
    return out


def state(x, today=None):
    """'Withdrawn', 'Expired' (validity date passed) or 'Valid'."""
    if x.get('withdrawn'):
        return 'Withdrawn'
    if x.get('validUntil') and x['validUntil'] < (today or _today()):
        return 'Expired'
    return 'Valid'


def starts_later(x, today=None):
    """1D19: a quotation whose validity has not begun yet — kept and shown, never counted as valid now."""
    return bool(x.get('validFrom')) and str(x['validFrom']) > (today or _today()) and state(x, today) == 'Valid'


def _view(x):
    import record_review
    out = {**x, 'state': state(x), 'reviews': record_review.summary(x)}
    out.pop('future', None)
    if starts_later(x):
        out['future'] = True
    return out


def listing():
    import quote_documents
    with _conn() as c:
        rows = _all(c)
    docs = quote_documents.of_all('record')
    for x in rows:
        x['files'] = docs.get(x['id']) or []
    return sorted((_view(x) for x in rows), key=lambda x: (x['state'] != 'Valid', str(x.get('createdAt') or '')), reverse=False)


def get(rec_id):
    with _conn() as c:
        row = c.execute('SELECT id,payload,created_at,updated_at FROM bm_quote_records WHERE id=?', (rec_id,)).fetchone()
    if not row:
        return None
    import quote_documents
    x = json.loads(row[1])
    x.update({'id': row[0], 'updatedAt': row[3], 'files': quote_documents.of('record', rec_id)})
    return _view(x)


def for_route(origin='', dest='', origin_geo=None, dest_geo=None):
    """The valid quote records for a route (the same From and the same To — by name, or by map point when both were
    picked from the suggestions), the newest per supplier."""
    if not (_key(origin) or _geo(origin_geo)) or not (_key(dest) or _geo(dest_geo)):
        return []
    best = {}
    # 1D19: from a port to its own town the two names are told apart letter by letter
    key = _key if place_key(origin) == place_key(dest) else place_key
    for x in listing():
        if x['state'] != 'Valid':
            continue
        if not (same_place(origin, origin_geo, x.get('origin'), x.get('originGeo'), key)
                and same_place(dest, dest_geo, x.get('destination'), x.get('destinationGeo'), key)):
            continue
        k = _key(x.get('supplier'))
        # 1D19: the one that can be used today comes before one that starts later, then the newest
        rank = (not x.get('future'), str(x.get('createdAt')))
        if k not in best or rank > (not best[k].get('future'), str(best[k].get('createdAt'))):
            best[k] = x
    return sorted(best.values(), key=lambda x: str(x.get('supplier') or '').lower())


def next_number(rows, day=None):
    """1C85 · numbered by the month it is added, like the jobs (J2612-01): Q2612-01, Q2612-02 … (job_renumber gave the
    earlier records their numbers by the month). After 99 in a month it runs on with three digits."""
    import job_numbers
    pre = 'Q' + (day or job_numbers.today()).strftime('%y%m') + '-'
    used = {int(m.group(1)) for m in (re.fullmatch(re.escape(pre) + r'(\d{2,3})', str(x.get('recordNo') or '')) for x in rows) if m}
    seq = next(i for i in range(1, 100000) if i not in used)
    return pre + '%02d' % seq


def save(data, actor, need_project=True, swapped=None):
    if not isinstance(data, dict):
        raise ValueError('Invalid quote record')
    if not data.get('validUntil') and data.get('validityNote'):   # 1C85: "valid 90 days" / "end of the month" → the end date
        import ai_quote_read
        data = ai_quote_read.validity(dict(data), set_from=False)
    supplier = _clean(data.get('supplier'), 160)
    if not supplier:
        raise ValueError('Write the supplier name')
    origin, dest = _clean(data.get('origin'), 200), _clean(data.get('destination'), 200)
    if not origin or not dest:
        raise ValueError('From and To are required')
    if _key(origin) == _key(dest):
        raise ValueError('From and To cannot be the same place')
    import project_no
    project = project_no.shown(_clean(data.get('project'), 60))           # 1D44
    if need_project and not project:                   # 1D41 (asked): a job finds its quotations by it
        raise ValueError(NEED_PROJECT)
    try:
        sst = float(data.get('sstPercent') or 0)
    except (TypeError, ValueError):
        raise ValueError('SST must be a percentage')
    if not 0 <= sst <= 30:
        raise ValueError('SST must be between 0 and 30 %')
    rec_id = _clean(data.get('id'), 40)
    now, who = _now(), audit_actor.actor_name(actor)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')   # one writer at a time (numbering, duplicates)
        rows = _all(c)
        fresh = '' if rec_id else once.new_id(data)
        if fresh and any(x['id'] == fresh for x in rows):   # 1D21: the same new form sent again (the answer of the first was lost): a change of the record it made
            rec_id, data = fresh, dict(data, rev=data.get('rev') or 1)
        old = next((x for x in rows if x['id'] == rec_id), None) if rec_id else None
        if rec_id and not old:
            raise KeyError('This quote record was deleted by someone else while you had it open. Save it as a new quote record to keep it.')
        number = (old or {}).get('recordNo')
        if not number:
            number = next_number(rows)
        rec = dict(old or {})
        rec.pop('routeId', None)   # 1C53: the 1C52 master route link is gone
        rec.update({'recordNo': number, 'supplier': supplier, 'origin': origin, 'destination': dest,
                    'originGeo': _geo(data.get('originGeo'), origin), 'destinationGeo': _geo(data.get('destinationGeo'), dest),
                    'project': project, 'quoteRef': _clean(data.get('quoteRef'), 60), 'quoteDate': _date(data.get('quoteDate')),
                    'validUntil': _date(data.get('validUntil')), 'validFrom': _date(data.get('validFrom')),   # 1C69: from … to
                    'currency': (_clean(data.get('currency'), 3) or 'MYR').upper(),
                    'sstPercent': round(sst, 2), 'lines': _lines(data.get('lines')), 'notes': _clean(data.get('notes'), 1000),
                    'updatedBy': who})
        for k in SHIPMENT_KEYS:          # 1C85
            rec.pop(k, None)
        rec.update(_shipment(data))
        for k in ('sstShare', 'sstNote', 'slips'):
            rec.pop(k, None)
        rec.update(_sst_part(data, sst))
        rec.update(_slips(data.get('slips')))
        if 'hiddenLines' in data or not old:              # a page that knows nothing of hidden fees leaves them as they are
            away = _hidden(data.get('hiddenLines'), len(rec['lines']))
            rec.pop('hiddenLines', None)
            if away:
                rec['hiddenLines'] = away
        if rec.get('validFrom') and rec.get('validUntil') and rec['validFrom'] > rec['validUntil']:
            raise ValueError('“Valid from” is after “valid until” — check the validity dates')
        src = data.get('source')
        if isinstance(src, dict) and not rec.get('source'):
            rec['source'] = {'sha': _clean(src.get('sha'), 64), 'name': _clean(src.get('name'), 200), 'ai': bool(src.get('ai'))}
        apart = [a for a in dict.fromkeys(_clean(a, 40) for a in (data.get('apart') if isinstance(data.get('apart'), list) else [])[:20]) if a]
        if apart:                                                       # 1D44: said to be another quotation than these
            rec['apart'] = list(dict.fromkeys(list(rec.get('apart') or []) + apart))[:20]
        if not old and data.get('askSame'):
            import quote_documents
            import quote_same
            docs = quote_documents.of_all('record')
            same = quote_same.among({**rec, 'id': ''}, [{**x, 'files': docs.get(x['id']) or []} for x in rows if x['id'] not in apart])
            if same:
                c.rollback()
                raise SavedAlready(same)
        for k in ('id', 'updatedAt', 'state'):
            rec.pop(k, None)
        if old:
            # 1C93: changed by someone else while this page had it open (another revision) — refused, unless what is sent
            # is exactly what is stored (the same person's save that went through but whose answer was lost)
            same = all(old.get(k) == rec.get(k) for k in CONTENT_KEYS)
            if 'rev' in data and not same and _rev(data.get('rev')) != _rev(old.get('rev')) and not once.mine(old, actor):
                raise Conflict('Someone else changed this quote record while you had it open — nothing was saved; your changes are still on the page.',
                               _conflict_info(old))
            if not same:
                rec.update({'rev': _rev(old.get('rev')) + 1, 'revAt': now, 'revBy': who})
        else:
            rec.update({'rev': 1, 'revAt': now, 'revBy': who})
        if old:
            rec.pop('reviews', None) if _changed(old, rec) else None   # a changed record is reviewed again
            # 1C87 (asked): an edit that changes the rates, the SST or the validity keeps what it had before — nothing
            # overwritten is lost; the earlier quotations (replaced) stay in "history", these corrections in "edits"
            fig = ('quoteRef', 'quoteDate', 'validFrom', 'validUntil', 'currency', 'sstPercent', 'sstShare', 'lines', 'hiddenLines')
            why = _clean(data.get('reason'), 300)     # 1D25: the page asks "overwrite?" and why; the answer stays with the figures of before
            if any(old.get(k) != rec.get(k) for k in fig) or (why and not same):
                snap = {k: old.get(k) for k in fig + SHIPMENT_KEYS if old.get(k) not in (None, '')}
                snap.update({k: old.get(k) for k in ('supplier', 'origin', 'destination', 'project', 'notes') if (old.get(k) or '') != (rec.get(k) or '')})
                if why:
                    snap['reason'] = why
                snap.update({'editedAt': now, 'editedBy': who, 'editedByUserId': (actor or {}).get('id')})
                rec['edits'] = [snap] + [e for e in (old.get('edits') or []) if isinstance(e, dict)][:MAX_EDITS - 1]
            once.stamp(rec, actor, now)
            c.execute('UPDATE bm_quote_records SET payload=?,updated_at=? WHERE id=?', (json.dumps(rec, ensure_ascii=False), now, rec_id))
        else:
            rec_id = fresh or str(uuid.uuid4())
            once.stamp(rec, actor, now)
            rec.update({'createdAt': now, 'createdBy': who, 'createdByUserId': (actor or {}).get('id')})
            c.execute('INSERT INTO bm_quote_records(id,payload,created_at,updated_at) VALUES(?,?,?,?)', (rec_id, json.dumps(rec, ensure_ascii=False), now, now))
        if not old and data.get('supersede'):
            told = _supersede(c, data.get('supersede'), rec_id, rec, actor, now)
            if swapped is not None:
                swapped.extend(told)
        audit_actor.log_event(c, 'quote_record', rec_id, 'UPDATE' if old else 'CREATE', actor, detail={'recordNo': number, 'supplier': supplier, **({'reason': _clean(data.get('reason'), 300)} if old and data.get('reason') else {})})
        c.commit()
    return get(rec_id)


MAX_HISTORY = 500   # 1C87: every earlier quotation is kept (asked: "even overwritten, still in my data") — was 20
MAX_EDITS = 200     # 1C87: the figures before each edit that changed the rates or the validity


def replace(rec_id, data, reason, actor):
    """1C83 · the supplier sent a new quotation for this route: it replaces the record's rates. The record keeps its
    number (QR-0007), its supplier and its route; the user says why (required); what it had before — the rates, the
    validity, the reference, the file — is kept in its history, newest first, with who replaced it, when and why.
    A withdrawn or expired record is usable again with the new rates; its reviews start again."""
    if not isinstance(data, dict):
        raise ValueError('Invalid quote record')
    why = _clean(reason, 300)
    if len(why) < 3:
        raise ValueError('Write why this quotation is replaced — e.g. "new rates from 1 Jan"')
    lines = _lines(data.get('lines'))
    try:
        sst = float(data.get('sstPercent') or 0)
    except (TypeError, ValueError):
        raise ValueError('SST must be a percentage')
    if not 0 <= sst <= 30:
        raise ValueError('SST must be between 0 and 30 %')
    vf, vu = _date(data.get('validFrom')), _date(data.get('validUntil'))
    if vf and vu and vf > vu:
        raise ValueError('“Valid from” is after “valid until” — check the validity dates')
    now, who = _now(), audit_actor.actor_name(actor)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')   # one writer at a time
        row = c.execute('SELECT payload, updated_at FROM bm_quote_records WHERE id=?', (rec_id,)).fetchone()
        if not row:
            raise KeyError('Quote record not found')
        rec = json.loads(row[0])
        last = next((h for h in rec.get('history') or [] if isinstance(h, dict)), {})
        if (once.mine(rec, actor, row[1]) and last.get('reason') == why and rec.get('lines') == lines and rec.get('sstPercent') == round(sst, 2)
                and [rec.get(k) or '' for k in ('validFrom', 'validUntil', 'quoteRef')] == [vf, vu, _clean(data.get('quoteRef'), 60)]):
            c.rollback()
            return dict(get(rec_id), again=True)   # 1D21: the same replacement sent again (its answer was lost): once is enough, also for the e-mails
        named = _clean(data.get('supplier'), 160)
        if named and _key(named) != _key(rec.get('supplier')) and not (_key(rec.get('supplier')) and (_key(rec.get('supplier')) in _key(named) or _key(named) in _key(rec.get('supplier')))):
            raise ValueError(f'This quotation is from {named}, the record is {rec.get("supplier")}\'s — save it as a new quote record instead')
        before = {k: rec.get(k) for k in ('quoteRef', 'quoteDate', 'validFrom', 'validUntil', 'currency', 'sstPercent', 'sstShare', 'sstNote', 'slips', 'lines', 'hiddenLines', 'notes', 'source') + SHIPMENT_KEYS if rec.get(k) not in (None, '')}
        before.update({'replacedAt': now, 'replacedBy': who, 'replacedByUserId': (actor or {}).get('id'), 'reason': why,
                       'wasState': state(rec)})
        # 1C85: rate by rate, what the new quotation changes (up / down / new / left out) — kept with the history entry and
        # sent to the managers and the COO with the reason
        import quote_changes
        changes = quote_changes.diff(rec.get('lines'), lines)
        # what the whole quotation comes to, before and after, for the cargo of the new one (or the old one's)
        new_cargo = _shipment(data).get('cargo') if 'cargo' in data else None
        cargo = new_cargo if new_cargo and (new_cargo.get('cbm') or new_cargo.get('kg')) else (rec.get('cargo') or {})
        both = quote_changes.totals(rec, {'lines': lines, 'sstPercent': sst, 'sstShare': data.get('sstShare'), 'mode': data.get('mode') if 'mode' in data else rec.get('mode'), 'cargo': new_cargo or rec.get('cargo')}, cargo)
        if both:                         # 1D22: load by load; the first one that both have a price for is the one said first
            first = next((t for t in both if t['was'] is not None and t['now'] is not None), both[0])
            before['totals'] = {'was': first['was'], 'now': first['now'], 'load': first['load'], 'cbm': cargo.get('cbm'), 'kg': cargo.get('kg'), **({'loads': both} if len(both) > 1 else {})}
        before.update({'changes': changes[:60], 'changeSummary': quote_changes.summary(changes)['text'],
                       'newRef': _clean(data.get('quoteRef'), 60), 'newValidFrom': vf, 'newValidUntil': vu})
        history = [h for h in (rec.get('history') or []) if isinstance(h, dict)]
        rec['history'] = [before] + history[:MAX_HISTORY - 1]
        rec.update({'quoteRef': _clean(data.get('quoteRef'), 60), 'quoteDate': _date(data.get('quoteDate')),
                    'validFrom': vf, 'validUntil': vu, 'currency': (_clean(data.get('currency'), 3) or rec.get('currency') or 'MYR').upper(),
                    'sstPercent': round(sst, 2), 'lines': lines, 'notes': _clean(data.get('notes'), 1000),
                    'withdrawn': False, 'withdrawnAt': '', 'replacedAt': now, 'updatedBy': who})
        if rec.get('replacedLines'):
            before['replacedLines'] = rec['replacedLines']
        for k in ('sstShare', 'sstNote', 'slips', 'hiddenLines', 'replacedLines', 'quotedWas', 'replacedByNo', 'replacedById'):   # 1D57: the prices taken out of the old one belong to the old one
            rec.pop(k, None)
        rec.update(_sst_part(data, sst))
        rec.update(_slips(data.get('slips')))
        away = _hidden(data.get('hiddenLines'), len(lines))
        if away:
            rec['hiddenLines'] = away
        if _clean(data.get('project'), 60) and not rec.get('project'):
            import project_no
            rec['project'] = project_no.shown(_clean(data.get('project'), 60))
        for k in SHIPMENT_KEYS:          # 1C85: the new quotation's details (the cargo, the term …) when it says them
            if k in data:
                rec.pop(k, None)
        rec.update({k: v for k, v in _shipment(data).items() if k in data})
        src = data.get('source')
        rec['source'] = {'sha': _clean(src.get('sha'), 64), 'name': _clean(src.get('name'), 200), 'ai': bool(src.get('ai'))} if isinstance(src, dict) and (src.get('sha') or src.get('name')) else None
        if not rec['source']:
            rec.pop('source')
        rec.pop('reviews', None)   # new rates are reviewed again
        rec.update({'rev': _rev(rec.get('rev')) + 1 if _rev(rec.get('rev')) >= 0 else 1, 'revAt': now, 'revBy': who})   # 1C93: a page open on the old rates is told
        for k in ('id', 'updatedAt', 'state'):
            rec.pop(k, None)
        once.stamp(rec, actor, now)
        c.execute('UPDATE bm_quote_records SET payload=?,updated_at=? WHERE id=?', (json.dumps(rec, ensure_ascii=False), now, rec_id))
        audit_actor.log_event(c, 'quote_record', rec_id, 'REPLACE', actor, detail={'recordNo': rec.get('recordNo'), 'reason': why})
        c.commit()
    return get(rec_id)


def _changed(a, b):
    keys = ('supplier', 'origin', 'destination', 'lines', 'validFrom', 'validUntil', 'sstPercent', 'sstShare', 'currency')
    return any(a.get(k) != b.get(k) for k in keys)


def _update(rec_id, actor, fn, action):
    now = _now()
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')   # one writer at a time (numbering, duplicates)
        row = c.execute('SELECT payload FROM bm_quote_records WHERE id=?', (rec_id,)).fetchone()
        if not row:
            raise KeyError('Quote record not found')
        rec = json.loads(row[0])
        fn(rec)
        if action != 'REVIEW':
            rec['updatedBy'] = audit_actor.actor_name(actor)
        c.execute('UPDATE bm_quote_records SET payload=?,updated_at=? WHERE id=?', (json.dumps(rec, ensure_ascii=False), now, rec_id))
        audit_actor.log_event(c, 'quote_record', rec_id, action, actor, detail={'recordNo': rec.get('recordNo')})
        c.commit()
    return get(rec_id)


def set_apart(rec_id, other, actor):
    """1D44 · two quotations that look the same are two: neither is called a copy of the other any more."""
    if not other or other == rec_id or not get(other):
        raise KeyError('Quote record not found')

    def go(rec):
        rec['apart'] = list(dict.fromkeys(list(rec.get('apart') or []) + [other]))[:20]
    return _update(rec_id, actor, go, 'APART')


def merge(keep_id, copy_id, actor):
    """1D44 · one quotation saved twice becomes one: the record that stays keeps its number, its prices and its history, takes the document of the
    copy and what it did not know itself (its project, the contact, the file read), and the copy is deleted. The audit log keeps the copy."""
    if str((actor or {}).get('role') or '').lower() not in ('admin', 'manager', 'coo'):
        raise PermissionError('Only a manager, the COO or an administrator can delete a quote record')
    if keep_id == copy_id:
        raise ValueError('Choose two quote records')
    import quote_documents
    now = _now()
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        got = {i: json.loads(p) for i, p in c.execute('SELECT id,payload FROM bm_quote_records WHERE id IN (?,?)', (keep_id, copy_id)).fetchall()}
        if len(got) < 2:
            c.rollback()
            raise KeyError('One of the two quote records is not there any more')
        a, b = got[keep_id], got[copy_id]
        took = [k for k in ('project', 'quoteRef', 'quoteDate', 'validFrom', 'validUntil', 'source', 'notes') + SHIPMENT_KEYS if not a.get(k) and b.get(k)]
        a.update({k: b[k] for k in took})
        import project_no
        also = [n for n in dict.fromkeys([*(a.get('alsoFor') or []), *(b.get('alsoFor') or []), *([b['project']] if b.get('project') else [])]) if not project_no.same(n, a.get('project'))]   # 1D49
        if also:
            a['alsoFor'] = also[:MAX_ALSO]
        a['apart'] = [x for x in a.get('apart') or [] if x != copy_id]
        if not a['apart']:
            a.pop('apart')
        a.update({'updatedBy': audit_actor.actor_name(actor), 'rev': max(1, _rev(a.get('rev')) + 1), 'revAt': now, 'revBy': audit_actor.actor_name(actor)})
        c.execute('UPDATE bm_quote_records SET payload=?,updated_at=? WHERE id=?', (json.dumps(a, ensure_ascii=False), now, keep_id))
        c.execute('DELETE FROM bm_quote_records WHERE id=?', (copy_id,))
        audit_actor.log_event(c, 'quote_record', keep_id, 'MERGE', actor, detail={'recordNo': a.get('recordNo'), 'copy': b.get('recordNo'), 'took': took})
        audit_actor.log_event(c, 'quote_record', copy_id, 'DELETE', actor, before=b, detail={'recordNo': b.get('recordNo'), 'supplier': b.get('supplier'), 'mergedInto': a.get('recordNo')})
        c.commit()
    quote_documents.move('record', copy_id, keep_id)
    return get(keep_id)


def delete_for(rec_id, project, actor):
    """1D65 (asked) · a quotation that serves several numbers (1D49, or two numbers on one paper) deleted for one of them: it stays for the others."""
    import project_no
    if str((actor or {}).get('role') or '').lower() not in ('admin', 'manager', 'coo'):
        raise PermissionError('Only a manager, the COO or an administrator can delete a quote record')

    def go(rec):
        own = [p for p in project_no._pieces(rec.get('project') or '')]
        also = [x for x in rec.get('alsoFor') or [] if isinstance(x, str)]
        left = [p for p in own if not project_no.same(p, project)]
        more = [x for x in also if not project_no.same(x, project)]
        if len(left) + len(more) == len(own) + len(also):
            raise KeyError('This quotation is not for %s any more' % project)
        if not left and not more:
            raise ValueError('It is for this project only. Delete the quotation')
        rec['project'] = ' & '.join(left) or more[0]
        more = [x for x in more if not project_no.same(x, rec['project'])]
        rec.pop('alsoFor', None)
        if more:
            rec['alsoFor'] = more
        rec.update({'rev': _rev(rec.get('rev')) + 1 if _rev(rec.get('rev')) >= 0 else 1, 'revAt': _now(), 'revBy': audit_actor.actor_name(actor)})
    return _update(rec_id, actor, go, 'NOT_FOR')


def delete(rec_id, actor):
    """1C85 · a quote record deleted for good (the audit log keeps what it was). Jobs that took a rate from it keep the
    rate; "open the quote" then says it is not there any more. A manager, the COO or an administrator only."""
    if str((actor or {}).get('role') or '').lower() not in ('admin', 'manager', 'coo'):
        raise PermissionError('Only a manager, the COO or an administrator can delete a quote record')
    import quote_documents
    files = quote_documents.of('record', rec_id)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        row = c.execute('SELECT payload FROM bm_quote_records WHERE id=?', (rec_id,)).fetchone()
        if not row:
            raise KeyError('Quote record not found')
        rec = json.loads(row[0])
        c.execute('DELETE FROM bm_quote_records WHERE id=?', (rec_id,))
        audit_actor.log_event(c, 'quote_record', rec_id, 'DELETE', actor, before=rec,
                              detail={'recordNo': rec.get('recordNo'), 'supplier': rec.get('supplier'), 'files': files})      # 1D55: its files, to bring it back whole
        c.commit()
    quote_documents.forget('record', rec_id)
    return {'deleted': True, 'id': rec_id, 'recordNo': rec.get('recordNo')}


def withdraw(rec_id, actor, back=False):
    def go(rec):
        rec['withdrawn'] = not back
        rec['withdrawnAt'] = '' if back else _now()
        for k in ('replacedByNo', 'replacedById'):      # it is in use again, or taken out of use by hand: no newer quotation did it
            rec.pop(k, None)
    return _update(rec_id, actor, go, 'RESTORE' if back else 'WITHDRAW')


def review(rec_id, note, actor):
    """Anyone with the Review right marks the quote record as reviewed."""
    import record_review

    def go(rec):
        try:
            record_review.add(rec, actor, note, state(rec))
        except record_review.AlreadyReviewed as exc:
            raise ValueError(str(exc))
    return _update(rec_id, actor, go, 'REVIEW')


def compare(trip, records=None):
    """1C52 · The comparison a request asks for: for each supplier with a valid quote record on the request's route,
    every requested vehicle gets that supplier's rate for the same vehicle (same words / size), and the total is
    trips × number of each vehicle × rate. Returns {'trips', 'suppliers': [{supplier, recordNo, lines, total, missing}],
    'cheapest'}."""
    import trip_requests
    trips = int(trip.get('trips') or 1)
    recs = records if records is not None else for_route(trip.get('origin'), trip.get('destination'), trip.get('originGeo'), trip.get('destinationGeo'))
    out = []
    for r in recs:
        lines, total, missing = [], 0.0, []
        for v in trip.get('lorries') or []:
            want = trip_requests.lorry(v.get('type') or '')
            best, best_score = None, 0
            for ln in r.get('lines') or []:
                # 1C87: only a fee with its own price (not included, at cost, to be advised, an alternative or a percentage)
                if not isinstance(ln, dict) or not (ln.get('rate') or 0) > 0 or ln.get('cond') or ln.get('alt') or str(ln.get('uom') or '').upper() == '%':
                    continue
                fx = 1 if (ln.get('currency') or 'MYR') == 'MYR' else (ln.get('fx') or 0)      # 1D27: in RM, or not compared
                if not fx:
                    continue
                ln = {**ln, 'rate': round(ln['rate'] * fx, 2)}
                if _key(ln.get('type')) == _key(v.get('type')):
                    score = 100
                else:
                    score = trip_requests.lorry_fits(want, trip_requests.lorry(ln.get('type') or ''))[0]
                if score >= 50 and (best is None or (score, -ln['rate']) > (best_score, -best['rate'])):
                    best, best_score = ln, score
            qty = int(v.get('qty') or 1) * trips
            if best:
                amount = round(best['rate'] * qty, 2)
                total += amount
                lines.append({'vehicle': v.get('type'), 'quoted': best['type'], 'rate': best['rate'], 'uom': best.get('uom') or 'TRIP', 'qty': qty, 'amount': amount})
            else:
                missing.append(v.get('type'))
                lines.append({'vehicle': v.get('type'), 'quoted': '', 'rate': None, 'uom': '', 'qty': qty, 'amount': None})
        sst = float(r.get('sstPercent') or 0)
        out.append({'recordId': r['id'], 'recordNo': r.get('recordNo'), 'supplier': r.get('supplier'), 'quoteRef': r.get('quoteRef'),
                    'validUntil': r.get('validUntil'), 'sstPercent': sst, 'currency': r.get('currency') or 'MYR',
                    'lines': lines, 'total': round(total, 2), 'totalWithSst': round(total * (1 + sst / 100), 2),
                    'missing': missing, 'complete': not missing})
    # the cheapest complete offer counts the SST (a supplier charging SST is dearer than the same rate without it)
    complete = [x for x in out if x['complete'] and x['total'] > 0]
    cheapest = min(complete, key=lambda x: x['totalWithSst'])['supplier'] if complete else ''
    return {'trips': trips, 'suppliers': sorted(out, key=lambda x: (not x['complete'], x['totalWithSst'])), 'cheapest': cheapest}


# ── 1C85: the company's own supplier quotations, read once into Quote records ──────────────────────────────────────
IMPORT_FILE = Path(__file__).resolve().parent.parent / 'data' / 'quote_records_1C85.json'


def import_actor():
    """The audit log needs an account: the first active administrator, named as the import."""
    with _conn() as c:
        r = c.execute("SELECT id FROM bm_users WHERE role='admin' AND active=1 ORDER BY id LIMIT 1").fetchone()
    if not r:
        raise ValueError('No administrator account yet — the quotations are added at the next start')
    return {'id': r[0], 'displayName': 'Import (supplier quotation files)', 'username': 'import', 'role': 'admin'}


def import_file(path=None, actor=None):
    """Create the quote records of an import file (app/data, kept on this computer only) that are not there yet: the
    same supplier with the same quotation no. is there already → skipped, so it runs once. A record with
    "replaceWith" is the supplier's first quotation, replaced by its requote (the reason kept in the history).
    Returns the record numbers created."""
    path = Path(path or IMPORT_FILE)
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding='utf-8'))
    actor = actor or import_actor()
    with _conn() as c:
        have = _all(c)
    seen = set()
    for x in have:
        for ref in [x.get('quoteRef')] + [h.get('quoteRef') for h in x.get('history') or [] if isinstance(h, dict)]:
            if ref:
                seen.add((_key(x.get('supplier')), _key(ref)))
    made = []
    version = int(data.get('version') or 1)
    for r in data.get('records') or []:
        if not isinstance(r, dict):
            continue
        rw0 = r.get('replaceWith') if isinstance(r.get('replaceWith'), dict) else None   # anything else is ignored
        refs = {_key(r.get('quoteRef'))} | ({_key(rw0.get('quoteRef'))} if rw0 else set())
        if any((_key(r.get('supplier')), ref) in seen for ref in refs if ref):
            # 1C85 · a corrected file (a higher "version"): a record the import made and nobody has changed since takes
            # the corrected dates, totals and fees — what a person typed or replaced is never overwritten
            now_ref = _key((rw0 or r).get('quoteRef'))
            old = next((x for x in have if _key(x.get('supplier')) == _key(r.get('supplier')) and _key(x.get('quoteRef')) == now_ref), None)
            reviewers = {x.get('by') for x in old.get('reviews') or [] if isinstance(x, dict)} if old else set()
            if old and version > int(old.get('importVersion') or 1) and old.get('createdBy') == actor.get('displayName') \
                    and (old.get('updatedBy') == actor.get('displayName') or old.get('updatedBy') in reviewers):   # a review is not a change
                _refresh(old['id'], {**{k: v for k, v in r.items() if k not in ('key', 'replaceWith', 'reason')}, **(rw0 or {})}, version)
                made.append(old.get('recordNo') + ' (corrected)')
            continue
        body = {k: v for k, v in r.items() if k not in ('key', 'replaceWith', 'reason')}
        rec = save(body, actor)
        _refresh(rec['id'], {}, version)
        if isinstance(r.get('replaceWith'), dict):
            rw = dict(r['replaceWith'])
            rec = replace(rec['id'], {k: v for k, v in rw.items() if k != 'reason'}, rw.get('reason') or 'Requote', actor)
        made.append(rec.get('recordNo'))
        for ref in refs:
            seen.add((_key(r.get('supplier')), ref))
    return made


REFRESH_KEYS = ('quoteDate', 'validFrom', 'validUntil', 'validityNote', 'sstPercent', 'notes') + SHIPMENT_KEYS


def _refresh(rec_id, data, version):
    """The corrected fields of an imported record (no history entry: it is the same quotation, read better)."""
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        row = c.execute('SELECT payload FROM bm_quote_records WHERE id=?', (rec_id,)).fetchone()
        if not row:
            return
        rec = json.loads(row[0])
        for k in ('quoteDate', 'validFrom', 'validUntil'):
            if k in data:
                rec[k] = _date(data.get(k))
        if 'sstPercent' in data:
            rec['sstPercent'] = round(float(data.get('sstPercent') or 0), 2)
        for k in ('validityNote', 'notes'):
            if k in data:
                rec[k] = _clean(data.get(k), 1000)
        if 'lines' in data:
            rec['lines'] = _lines(data.get('lines'))
        rec.update({k: v for k, v in _shipment(data).items() if k in data})
        rec['importVersion'] = version
        before = json.loads(row[0])
        if any(before.get(k) != rec.get(k) for k in CONTENT_KEYS):   # 1C93: a page open on the old reading is told
            rec.update({'rev': max(_rev(before.get('rev')), 0) + 1, 'revAt': _now(), 'revBy': 'Quote records import'})
        for k in ('id', 'updatedAt', 'state'):
            rec.pop(k, None)
        c.execute('UPDATE bm_quote_records SET payload=?,updated_at=? WHERE id=?', (json.dumps(rec, ensure_ascii=False), _now(), rec_id))
        c.commit()


IMPORT_FLAG = 'quote_records_import_1C85'


def auto_import_on_start():
    """Called by server.py at start-up: the quotations of the import file that are not in Quote records yet are added
    (or corrected, when the file is a newer version). Done once per version of the file: after that only one small
    setting is read (the file and the records are not). Never raises into the server. BM_IMPORT_QUOTE_RECORDS=0 turns it off."""
    import os
    if os.environ.get('BM_IMPORT_QUOTE_RECORDS', '1') == '0' or not IMPORT_FILE.exists():
        return
    try:
        version = int(json.loads(IMPORT_FILE.read_text(encoding='utf-8')).get('version') or 1)
        with _conn() as c:
            c.execute('CREATE TABLE IF NOT EXISTS bm_app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL)')
            row = c.execute('SELECT value FROM bm_app_settings WHERE key=?', (IMPORT_FLAG,)).fetchone()
        if row and int(json.loads(row[0]) or 0) >= version:
            return
        made = import_file()
        with _conn() as c:
            c.execute('INSERT INTO bm_app_settings(key, value, updated_at) VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, '
                      'updated_at=excluded.updated_at', (IMPORT_FLAG, json.dumps(version), _now()))
            c.commit()
        new = [m for m in made if not m.endswith('(corrected)')]
        fixed = len(made) - len(new)
        if new:
            print(f'[Startup] Quote records: {len(new)} supplier quotation(s) added ({new[0]} … {new[-1]}) — once; they are in the database now.', flush=True)
        if fixed:
            print(f'[Startup] Quote records: {fixed} imported quotation(s) corrected (dates, a total) — once.', flush=True)
    except Exception as exc:   # noqa: BLE001
        print('[Startup] Quote records import skipped:', type(exc).__name__, str(exc)[:240], flush=True)
