"""BoilerMech 1D00 · a quotation written in sentences — the fees in it, and whether the price is a lump sum.

Many suppliers do not send a fee list: "We are pleased to quote RM 3,500 per trip for delivery from Example Site to Example
Town by 10 ton lorry, inclusive of toll. Crane RM 2,800 per day. Unloading by others." quote_text_read.py reads tables and
"Name: RM 1.00 per trip" lines; a paragraph, a chat message or a price for the whole job comes here:

  · every amount of a sentence with the words that belong to it (before it, or after it: "RM 3,500 for delivery …"), its
    unit, its quantity ("x 2 lorries", "for 3 days", "4 workers x RM 180 x 3 days"), its minimum;
  · what is not a fee: SST, a total, the old price ("previously RM 2,500"), a cargo value, a credit limit, the amount in
    words, a phone or PO number;
  · what the price covers ("inclusive of …", "covering …", "the scope includes …") and what it does not ("by others",
    "not included", "to be arranged by consignee");
  · one price for the whole job — a lump sum — is said so, with what it covers; a break-down that adds up to it is read fee
    by fee and the price is their total.

    sentences(text)          -> the sentences of a paragraph
    fees_of(sentence, ctx)   -> [fee words as dicts] (quote_text_read makes them into fees)
    covers(sentence), leaves_out(sentence) -> names
Pure functions, nothing stored. Synthetic examples only."""
import re

_F = re.I
NUM = r'(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)'
CUR = r'RM|MYR|USD|US\$|SGD|S\$|EUR|€|CNY|RMB|IDR|THB|BND'
CODE = {'RM': 'MYR', 'MYR': 'MYR', 'USD': 'USD', 'US$': 'USD', 'SGD': 'SGD', 'S$': 'SGD', 'EUR': 'EUR', '€': 'EUR', 'CNY': 'CNY', 'RMB': 'CNY',
        'IDR': 'IDR', 'THB': 'THB', 'BND': 'BND'}
COUNT_WORD = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10,
              'satu': 1, 'dua': 2, 'tiga': 3, 'empat': 4, 'lima': 5}

# ── sentences ───────────────────────────────────────────────────────────────────────────────────────────────────────
_ABBR = re.compile(r'\b(no|nos|sdn|bhd|st|mr|ms|mrs|dr|approx|incl|excl|inc|exc|min|max|qty|e\.g|i\.e|etc|vs|jln|ref|hrs?|pls|kgs?|wt|est|ext|dim|ltd|pte|co|a\.m'
                   r'|p\.m|tel|attn|chg|chgs|cust|doc|docs|surch|b\.l|d\.o|t\.h\.c|cntr|dept|govt|u)\.(?=\s|$)', _F)


def sentences(text):
    """The sentences of a paragraph: "Sdn. Bhd.", "min. RM 60", "1. Ocean freight" and "RM 1,200.00" do not end one."""
    t = re.sub(r'[ \t]+', ' ', str(text or '')).strip()
    unit_end = lambda m: re.match(r'(?:hrs?|kgs?|cntr|trip)$', m.group(1), _F) and re.search(r'(?:/|\bper\s)\s*$', t[:m.start()], _F) and re.match(r'\s+[A-Za-z]{3}', t[m.end():])     # "RM 175/hr. Port storage at cost."
    t = _ABBR.sub(lambda m: m.group(0) if unit_end(m) else m.group(1) + '\x01', t)
    t = re.sub(r'(^|\s)(\d{1,2})\.(?=\s+[A-Za-z])(?<!\d\d\d\.)', lambda m: m.group(1) + m.group(2) + '\x01' if not m.group(1) or re.search(r'[.;:!?]\s*$', t[:m.start() + 1])
               else m.group(0), t)
    t = re.sub(r'(^|[.;:!?]\s+)([a-hA-H])\.(?=\s)', lambda m: m.group(1) + m.group(2) + '\x01', t)
    out = []
    for part in re.split(r'(?<=[.!?])\s+(?=[A-Za-z0-9•("\'*\-])|\s*[•▪●]\s*|\n+', t):
        part = part.replace('\x01', '.').strip(' \t')
        if part:
            out.append(part)
    return out


# ── the amounts of a sentence ───────────────────────────────────────────────────────────────────────────────────────
_AMT = re.compile(rf'(?<![\w.,/])(?:(?P<cur>{CUR})\s*\.?\s*)?(?P<num>{NUM})(?P<k>\s?k(?![a-z]))?(?:\s*/-|\.-|\.?/=)?(?:\s*(?P<cur2>{CUR})\b(?!\s*\d))?', _F)
_PCT = re.compile(rf'(?<![\w.,])\+?\s*(?P<num>{NUM})\s*%', _F)
UNIT_WORD = (r"(?:\d{1,2}\s*-?\s*(?:ft|feet|'|footer|tons?|tonnes?|t|wheeler)?\s*)?(?:flat\s*-?\s*bed|low\s*-?\s*(?:bed|loader)|side\s*-?\s*loader|trailer|prime\s+mover)s?(?:\s+trailers?)?|(?:20|40|45)\s*(?:'|ft|feet|footer)?\s*(?:gp|dc|dv|hc|hq|fr|ot|rf)?(?:\s*container)?|cbm|m3|m³|cubic\s+met(?:er|re)|w\s*/\s*m|wm|r\s*/\s*t|rt|frt|revenue\s+ton(?:ne)?"
             r'|b\s*/\s*l|bl|hbl|mbl|awb|bill\s+of\s+lading|sets?(?:\s+of\s+(?:b\s*/\s*l|bl|documents?|docs?))?|trips?|ways?|containers?|cntrs?|ctns?|ctrs?|box(?:es)?|teu|tons?|tonnes?|metric\s+tons?|mt|kgs?|kilos?'
             r'|days?|nights?|hours?|hrs?|hr|weeks?|months?|lots?|shipments?|shpt|shpts|consignments?|jobs?|units?|nos?|pcs|pieces?|pallets?|packages?|pkgs?|cartons?|crates?|cases?'
             r'|declarations?|permits?|forms?|entry|entries|documents?|docs?|lorry|lorries|trucks?|trailers?|loads?|moves?|person|pax|man|men|workers?|cranes?|visits?|times?|voyages?|drops?'
             r'|kontena|hari|jam|lori|tan|orang|perjalanan|penghantaran')
_PER = re.compile(rf'^\s*(?:nett?\.?|only|sahaja|\(nett?\))?\s*,?\s*\(?\s*(?:/\s*|\bper\s+|\ba\s+|\beach\s+|\bevery\s+|\bsetiap\s+|\bse(?=trip|hala|hari|jam)|\bfor\s+(?:each|every|one|1)\s+|\bper\s*/\s*)(?P<x>(?:extra|additional|subsequent|further|other)\s+)?'
                  rf'(?P<u>{UNIT_WORD}|hala|trip)\b\'?(?P<or>\s*(?:/|or|atau)\s*(?:mt|ton|tonne|rt|1,?000\s*kgs?|m3|cbm)\b)?(?P<hi>[\s,(]*whichever\s+(?:is\s+)?(?:higher|greater|more|the\s+higher))?\s*\)?', _F)
_PER2 = re.compile(rf'^\s*(?:/\s*|per\s+)(?P<u>{UNIT_WORD})\b', _F)
_EACH = re.compile(r'^\s*(?:nett?\s*)?(?:each|ea\b\.?|sehala|sejam|sehari|setrip|one\s+way)\b', _F)
_LS = re.compile(r'^\s*(?:nett?\s*)?[,(]?\s*(?:as\s+(?:a\s+)?)?(?:lump\s*-?\s*sum|lumpsum|l\s*/\s*s\b|ls\b|secara\s+pakej|secara\s+pukal)\)?', _F)
LUMP = re.compile(r'\blump\s*-?\s*sum|\blumpsum\b|\bl\s*/\s*s\b|\bpackage\s+(?:price|rate|deal|cost)\b|\bpakej\b|\bpukal\b|\bturn\s*-?key\b|\ball[\s-]*in(?:clusive)?\b(?!\s+(?:the|our|your|this)\b)'
                  r'|\b(?:whole|entire|complete|overall|full)\s+(?:[a-z-]+\s+){0,2}(?:job|works?|service|scope|shipment|project|package|door|process|move)\b|\bone\s+(?:price|lump)\b|\bkeseluruhan\b|\bfor\s+everything\b|\bborong\b|\bsiap\s+(?:hantar|pasang|kerja)\b|\bfrom\s+a\s+to\s+z\b', _F)
TOTAL = re.compile(r'\b(?:grand\s+total|altogether|sub\s*-?\s*total|total|jumlah)\b', _F)
_TAX = re.compile(r'\b(?:sst|gst|vat|service\s+tax|sales\s+tax|cukai(?:\s+\w+)?)\b[^,;+]{0,24}$', _F)
_OLD = re.compile(r'\b(?:previous(?:ly)?(?!\s+(?:conversation|discussion|call|e-?mail|mail|message|chat|talk|reply|request|enquiry|inquiry|meeting|correspondence|phone))|formerly|was|were|instead\s+of(?!\s+\d+\s*(?:trips?|days?|units?|containers?)?\s*[:;,-])|original(?:ly)?|old\s+(?:rate|price)|earlier(?!\s+(?:conversation|discussion|call|e-?mail|mail|message|chat|talk|reply|request|enquiry|inquiry|meeting|correspondence|phone))|reduced\s+from|down\s+from|asal(?:nya)?|sebelum\s+ini|(?<!as\s)usual(?:ly)?|normal\s+price|compared\s+(?:to|with)|last\s+(?:rate|price|time))\b[^,;]{0,40}$|\bold\s*:\s*$|\(\s*old\s*$|(?:\(|\b(?:up|down|nego\w*|increased?|decreased?|reduced?|adjusted?|changed?|revised)\s+)(?:it\s+)?from\s*$', _F)
_VALUE = re.compile(r'\b(?:value|valued|worth|insured\s+(?:sum|amount)|sum\s+insured|liabilit\w+|limit(?:ed)?|coverage|credit|budget|nilai|exceed\w*|up\s+to(?:\s+a)?\s+max\w*|maximum(?:\s+(?:of|claim))?|deposit\s+of|refundable|target(?:\s+price)?|bank\s+in)\b[^,;]{0,40}$', _F)
_MIN = re.compile(r'\bmin(?:imum)?\.?\s*(?:(?:storage|handling|freight|monthly|daily|chargeable|billable|total)\s+)?(?:charges?|chargeable|premium|amount|bill(?:ing)?|fee)?\s*(?:of|is|at|:|=|@|-)?\s*$', _F)
_EQ = re.compile(r'(?:=|\bequals?(?:\s+to)?|\bamount(?:s|ing)?\s+to|\btotal(?:l?ing)?(?:\s+(?:of|to|is))?|\bi\.e\.|\bcomes?\s+to)\s*:?\s*$', _F)
_NOT_AMT = re.compile(r'^\s*(?:[-–]\s*\d+\s*)?(?:kgs?|kilos?|cbm|m3|m³|cm|mm|m\b|metres?|meters?|tons?|tonnes?|mt|t\b|pcs|pkgs?|packages?|cases?|cartons?|pallets?|units?|nos?|ft|feet|\'|"|days?|hours?|hrs?|trips?|km|gp|hc|hq|x\b|×'
                      r'|sets?|workers?|lorr\w+|trucks?|containers?|weeks?|months?|am\b|pm\b|st\b|nd\b|rd\b|th\b|hari|jam|tan|persons?|pax|men\b|nights?|shipments?|wheel\w*|footer|options?|working|calendar|axles?|%)', _F)
_CODE_BEFORE = re.compile(r'(?:\b(?:po|p\.o|ref|no|nos|tel|fax|h/?p|phone|contact|project|job|quotation|invoice|lot|jalan|unit|floor|level|page|item|year|sst|reg|rfq|k|form|version|rev|class|imo|un)\b\.?\s*(?:no\.?|number)?\s*[:#]?\s*|#)$', _F)


_NORMAL = re.compile(r'\b(?:our|the|a)\s+(?:normal|usual|standard|regular|list|published|original)\s+(?:rates?|prices?|charges?|tariffs?)\b[^;]{0,140}$', _F)
_BUT = re.compile(r'^[^;.]{0,40}[;,.]?\s*(?:however|but|yet|we\s+(?:will|can|are)|for\s+(?:you|this)|reduc|special|now\b)[^.]{0,120}\b(?:reduc\w*|discount\w*|lower\w*|special\w*|only|instead|now|to\s+(?:rm|myr|usd))\b', _F)


def was_normal(lead, rest):
    """1D12 · the price a supplier names only to come down from it: "Our normal rate for … is RM 2,630 per trip; however … reduce it to …"."""
    return bool(_NORMAL.search(lead) and _BUT.search(rest))


def _amounts(s, bare=False):
    """[{cur, v, a, b, pct}] — the amounts written in a sentence, in order. bare: a plain number is a price when a unit
    follows it ("1,350/trip"), it has cents, or it ends the statement ("empty return 250")."""
    out = []
    for m in _AMT.finditer(s):
        raw = m.group('num')
        cur = m.group('cur') or m.group('cur2') or ''
        a, b = m.start(), m.end()
        v = float(raw.replace(',', ''))
        if m.group('k'):
            v *= 1000
        rest = s[b:]
        if re.match(r'\s*%', rest):
            continue
        # 1D24: the headings of a table on one line: "LCL (per CBM) RM 20' GP (RM)" — the 20 is the next column's size
        if cur and raw in ('20', '40', '45') and re.match(r"\s*(?:['\u2019\u2032]|f(?:ee)?t\b|footers?\b|(?:gp|dc|hc|hq|ot|fr|rf)\b)", rest, _F):
            continue
        if not cur:
            if not bare or re.match(r'\.\d', rest) or re.match(r'\s*[/\-.]\s*\d', rest) and not _PER.match(rest) or re.search(r'\d\s*[/\-.x×]\s*$', s[:a]) or _CODE_BEFORE.search(s[:a]):
                continue
            unit = _PER.match(rest) and not re.match(r'\s*a\s', rest, _F)
            cents = re.search(r'\.\d{2}$', raw) and not _NOT_AMT.match(rest)
            size_ = v >= 100 and re.match(r"\s*(?:nett?\s+)?(?:for|untuk)\s+(?:the\s+|a\s+|an\s+|each\s+|per\s+)?\d{1,2}\s*-?\s*(?:footer|ft|feet|'|tons?|tonner|tan)", rest, _F) and not re.search(r'\d\s*$', s[:a])
            ends = size_ or v >= 20 and not re.match(r'(?:19|20)\d\d$', raw) and re.fullmatch(r'\d{2,4}(?:\.\d+)?|\d{1,3}(?:,\d{3})+(?:\.\d+)?', raw) and re.match(r'\s*(?:nett?\.?|only)?\s*(?:[.,;]|$|and\b|&|\(|because\b|but\b|if\b|lah?\b|ya\b|ok\b|all\s+in\b|each\b|one\s+way\b|cash\b|inclusive\b|incl\b|including\b|excl|not\s+incl|tak\b|no\s+sst)', rest, _F) \
                and re.search(r"[A-Za-z)]\s*(?:[:=@\-–]|at|is)?\s*$", s[:a])
            if not (unit or cents or ends):
                continue
            weak = not unit and not cents and not size_
        else:
            weak = False
        neg = bool(re.search(r'[-−–]$', s[:a]) and re.search(r'(?:^|\s)[-−–]$', s[:a]))
        out.append({'cur': CODE.get(cur.upper(), '') if cur else '', 'v': -v if neg else v, 'a': a, 'b': b, 'pct': False, 'weak': weak})
    for m in _PCT.finditer(s):
        out.append({'cur': '', 'v': float(m.group('num').replace(',', '')), 'a': m.start(), 'b': m.end(), 'pct': True, 'weak': False})
    out.sort(key=lambda x: x['a'])
    return out


def priced(s):
    return bool(_amounts(s))


# ── the words of a fee ──────────────────────────────────────────────────────────────────────────────────────────────
_OPEN = re.compile(r"^\W*(?:[a-h][.)]\s+|\d{1,2}[.)]\s+|(?:dear|hi|hello|hey|salam|good\s+(?:day|morning|afternoon|evening))\b[^,.:!]{0,40}(?:[,.:!]\s*|$)|(?:boss|bro|sis|sir|madam|miss|ms|mr|mdm)\b[^,.:]{0,24}[,.:]\s*"
                   r'|(?:as\s+(?:spoken|discussed|per|requested|mentioned|agreed)|with\s+reference\s+to|refer(?:ring)?\s+to|further\s+to|regarding|re(?!-)|reference\s+to|following\s+(?:our|your|the)|in\s+addition|additionally|besides|furthermore|for\s+your\s+info|noted|thanks?(?:\s+you)?|ok(?:ay)?|yes|sure|based\s+on\s+(?:your|the|our))\b[^,.:]{0,70}(?:[,.:]\s*|$)'
                   r'|based\s+on\s+[^,]{3,50},\s*|for\s+your\s+(?:information|reference|perusal|kind\s+attention)\s*,?\s*)', _F)
_FILL = set("""we our us i my are is am be been being was pleased glad happy delighted to quote quoted quoting offer offering offered you your yours the a an as follow follows following below please pls plz kindly
 find note noted noting that would like can could may will shall propose proposed submit confirm confirmed hereby herewith best lowest special quotation quotations rate rates price prices pricing priced cost costs costing
 charge charges charged charging fee fees of for at it its this these see refer revised new latest current updated here hereto attached enclosed do doing give giving provide providing here's there so then now just
 arrange standard normal usual basic general current only about around approx approximately estimated roughly with thanks and plus also another extra further total amount amounting sum value price's how much hope able today ourselves inform informed advise advised advice
 addition following: subject applicable by or but if on in into from ref regarding have has had very much good more any all where which while whereas harga kami untuk ialah adalah sebut kadar caj sebanyak dengan yang ini adalah
 however moreover there regret final stands firm boss say says said my managed sudah kira semua summarise summarize wish dan bagi kos boleh beri tawarkan menawarkan ingin mengemukakan cik tuan puan nett net say let make means come comes comeup up said mentioned same given giving need needs needed use using required""".split())
# words that are part of a fee's name even though they are in the list above ("extra day", "charges for …" are looked at first)
_KEEP_FIRST = re.compile(r"^(?:extra|additional|subsequent|further)\s+(?:day|hour|trip|night|stop|point|drop|labou?r|worker|km|mileage|charge\s+for)", _F)
_RIGHT = re.compile(r"(?:\s+|^)(?:is|are|was|be|will\s+be|would\s+be|shall\s+be|can\s+be|may\s+be|will|would|shall|to\s+be|at|of|for|from|to|by|with|@|:|=|-|–|—|around|about|approx\.?|approximately|estimated(?:\s+at)?|only|costs?|costing|priced|price|prices"
                    r"|rate|rates|quoted|charged?|charging|charges\s+(?:is|are|at|of)|charged\s+(?:at|an?)|subject\s+to(?:\s+an?)?|applicable|additional|extra|another|(?<!dagang\s)nett?|(?-i:a)|an|the|our|on|it|and|or|plus|per|x|×|ialah|adalah|sebanyak|dikenakan|harga(?:nya)?|kami|say|as|usd|rm|myr|we\s+(?:can|could|will)?\s*(?:do|offer|quote|charge)(?:\s+you)?|you)\s*$", _F)
_WE = re.compile(r"^.*\b(?:we|i|kami|they|he|she|our\s+company|the\s+company|our\s+side|hauliers?|transporters?|forwarders?|(?:our|the|my)\s+(?:local\s+)?(?:agents?|liners?|carriers?|suppliers?|contractors?)|shipping\s+lines?)\b[\w\s',]{0,50}?\b(?:quoted?|quoting|offer(?:ed)?|offering|asking|charged|propose|submit|confirm|charge|provide|give|do|inform|advise|menawarkan|tawarkan|need|use|proceed|estimate|arrange|wish|able)\b(?:\s+(?:you|that|with|our|the|a|an|at|for|to|in|below|as|follows?|use|arrange|this|your)\b)*\s*", _F)
SERVICE = re.compile(r"freight|wooden\s+(?:case|crate|box)|\bgri\b|adjustment|\blevy\b|amend|accommodation|lodging|allowance|\bfuel\b|diesel|bunker|tailgate|\b(?:additional|extra|subsequent)\s+(?:day|hour|trip|night|stop|drop|point)s?\b|\bvan\b|driver|helper|tipper|consumable|\bo/f\b|\ba/f\b|transport|truck|lorr(?:y|ies)|trailer|haulage|deliver|pick[\s-]*up|collection|crane|forklift|rigg|lifting|hiab|low[\s-]*(?:bed|loader)|side[\s-]*loader|custom|clearance|forwarding|declar|permit|escort|insur|fumigat"
                     r"|document|\bdocs?\b|b\s*/\s*l|\bbl\b|d\s*/\s*o|\bdo\b|\bthc\b|terminal|handling|storage|warehous|demurrage|detention|waiting|standby|overtime|overnight|manpower|labou?r|worker|supervisor|unload|loading|stuff|mobili[sz]|seal|\bedi\b|dagang\s*net|surcharge|\bbaf\b|\blss\b|\b(?:pss|ams|ens|isps|ebs|gri|caf|sts|cic|fsc|ssc|psc|vgm|acd|afr|telex)\b|\bk[1-9]\b"
                     r"|\btoll?\b|\btolls\b|survey|certificate|air\s+(?:freight|shipment)|\blcl\b|\bfcl\b|container|shipment|\b(?:20|40|45)\s*'?\s*(?:gp|hc|hq|ft|fr|ot|dc)?\b|door\s*[\s-]*to|packing|crating|lashing|shifting|moving|install|dismantl|removal|jacking|barge|vessel|courier|duty|tax|cancel|re-?delivery"
                     r"|pengangkutan|lori|kren|angkat|memindah|penghantaran|upah|kastam|dokumen|simpanan|menunggu|pekerja|trip\b|\bmove\b|security|awb|local\s+charges?|port\s+charges?|\bempty\b|return|agency|admin|service|works?\b|job\b|rental|hire|sewa|flat\s*bed|prime\s+mover|\bton(?:ne)?s?\b", _F)
_ROUTE = re.compile(r"\b(?:from|ex|dari)\s+(?P<o>[A-Z][\w'’&/ .()-]{1,45}?)\s+(?:to|ke|[-–>→]+)\s+(?P<d>[A-Z][\w'’&/ ()-]{1,45}?)(?=\s*(?:[,.;:(]|$|\bby\b|\busing\b|\bwith\b|\bat\b|\bis\b|\bfor\b|\bvia\b|\bon\b|\bdengan\b|\ball\b|\bincl|\bRM|\bUSD|[-–]\s))", 0)


def _tidy(t):
    t = re.sub(r'\s+', ' ', str(t or '')).strip(' \t,;:.-–—=@+&|*')
    while t.count('(') > t.count(')') and t.endswith('('):
        t = t[:-1].rstrip()
    if t.count('(') > t.count(')'):
        t = t[:t.rfind('(')].rstrip(' ,;:-–') if len(t) - t.rfind('(') < 4 else t + ')'
    if t.count(')') > t.count('('):
        t = t.replace(')', '', 1).strip()
    return t


_BELOW = re.compile(r"\s*\b(?:(?:is|are)\s+)?(?:as\s+(?:per\s+)?(?:below|follows?|following|stated|attached)|(?:stated\s+|listed\s+|given\s+)?below|seperti\s+(?:berikut|di\s+bawah))\b.*$", _F)
_THEN = re.compile(r"^.*\b(?:as\s+(?:per\s+)?(?:below|follows?|following)|(?:as\s+)?below|seperti\s+berikut)\s*[,:;.-]+\s*(?P<w>\S.*)$", _F)


IN_WORDS = re.compile(r"\W*\b(?:(?:is|at|be|of|only)\s+)*(?:(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty"
                      r"|seventy|eighty|ninety|hundred|thousand|million|and|satu|dua|tiga|empat|lima|enam|tujuh|lapan|sembilan|puluh|belas|ratus|ribu)[\s-]+)*(?:hundred|thousand|ratus|ribu|ringgit)(?:\s+(?:and|one|two|three|four|five|six"
                      r"|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|ringgit|sen|cents?|only|sahaja|dua|tiga|empat|lima|enam|tujuh|lapan"
                      r"|sembilan|puluh|belas|ratus))*\s*$", _F)
_SHOULD = re.compile(r"^(?:should|if|in\s+case|jika|kalau|sekiranya)\s+(?:(?:you|u|there\s+is|the\s+\w+|anda|tuan|nak|mahu)\b)?\s*(?:also\s+)?(?:(?:need|needs|want|wants|require|requires|wish|prefer|use|using|take|choose|go\s+(?:for|by|with)|opt\s+for|by|with|nak|mahu|perlu(?:kan)?|pakai|guna)\b)?\s*(?:(?:us\s+)?to\s+(?:provide|arrange|supply|use|have|include|do|handle|clear|settle|go\s+through"
                     r"|bring|prepare)\s+)?(?:for\s+|the\s+|an?\s+|any\s+|our\s+)?(?P<w>[^,]{3,70}?)\s*(?:,.*|\b(?:there|we|it|then|please|also|add|plus|extra)\b.*)?$", _F)
_IF_NEED = re.compile(r"^\W*(?:if|when|should|kalau|jika)\s+(?:you\s+|u\s+|the\s+lorry\s+|lorry\s+|it\s+|we\s+|there\s+is\s+|nak\s+)?(?:also\s+)?(?:need|needs|have|has|want|wants|require|requires|required|nak|perlu)?\s*(?:to\s+)?(?:be\s+)?(?P<w>[A-Za-z][^,.;]{3,70})", _F)


def strip_words(t):
    """The fee's own words of what stands before (or after) its price — "Our freight is", "the cost of shifting one unit
    boiler drum using low loader is", "we are pleased to quote you" -> "freight", "shifting one unit …", ""."""
    t = _tidy(t)
    t = re.sub(r"^[A-Z][a-z]{1,12},\s+(?=(?:our|we|i|can|pls|please|price|the|for|noted|just|this|below|same|rate|harga|kindly|as|per)\b)", '', t)      # "Alex, our price …"
    t = re.sub(r"\b(price|cost|rate|charges?|quotation|offer)\s+(?:as\s+per|based\s+on|according\s+to)\s+(?:the\s+|your\s+)?(?:[a-z]+\s+){0,2}(?:drawings?|sketch|photos?|packing\s+list|list|details?|dimensions?|e-?mail|enquiry|request|specs?|specifications?)\s+(?=(?:for|of)\b)", r'\1 ', t, flags=_F)      # "Price as per attached drawing for wooden case …"
    whole = t
    # "… our charges would come up to Ringgit Malaysia: Six Thousand Two Hundred only": the job is before it, the words are the price
    t = _tidy(re.sub(r'\W*\b(?:ringgit\s+malaysia|malaysian\s+ringgit)\b.*$', '', t, flags=_F))
    t = _tidy(IN_WORDS.sub('', t))
    m = _SHOULD.match(t)
    own_ = strip_words(t.split(',', 1)[1]) if m and ',' in t else ''
    if own_ and _is_service(own_):
        return own_                                                  # "should the driver be required to stay overnight, accommodation of RM 120"
    if m and len(m.group('w')) >= 4:
        t = m.group('w')                                             # "should you need us to provide the tarpaulin, there will be …"
    m = re.match(r"^.*\b(?:implement|impos|introduc|announc|lev(?:y|i))\w*\s+(?:an?\s+|the\s+|new\s+)*(?P<w>[A-Za-z].{1,60})$", t, _F)
    if m and re.search(r'\b(?:lines?|carriers?|liners?|ports?|terminals?|airlines?|customs)\b', t[:m.start('w')], _F):
        t = m.group('w')                                             # "the shipping line has implemented GRI of USD 200"
    m = re.match(r"^(?P<j>.{8,}?),?\s+(?:our|the)\s+(?:total\s+)?(?:charges?|price|cost|quotation|offer|fee)s?\s+(?:would|will|shall|is|are|comes?|works?)\b[\w\s]*$", t, _F)
    if m and _is_service(m.group('j')):
        t = m.group('j')
    t = _tidy(re.sub(r'\b(?:quot\w+\s+)?on\s+(?:an?\s+)?per\s+[\w/]+\s+basis\b', '', t, flags=_F))
    for _ in range(4):
        n = _OPEN.sub('', t)
        if n == t:
            break
        t = n.strip()
    m = re.match(r'^(.*):\s*(\S.*)$', t)
    if m and _is_service(m.group(2)):                               # "broken down as follows: haulage"
        t = m.group(2)
    m = _THEN.match(t)
    if m and (_is_service(m.group('w')) or re.search(r"\b(?:20|40|45)\s*'", m.group('w'))):
        t = m.group('w')                                             # "the cost is as follows, 2 x 40'FR from A to B"
    t = _BELOW.sub('', t)
    m = _WE.match(t)
    if m:
        t = t[m.end():]
    for _ in range(12):
        n = _RIGHT.sub('', t)
        n = _tidy(n)
        if n == t:
            break
        t = n
    words = t.split(' ')
    i = 0
    while i < len(words) and not _KEEP_FIRST.match(' '.join(words[i:])) and words[i] not in ('DO', 'A') and re.fullmatch(r"[A-Za-z'’]+[,.:;]?", words[i]) and re.sub(r"[^a-z'’]", '', words[i].lower()).strip("'’") in _FILL:
        i += 1
    if i < len(words) and words[i][:1].islower() and i and re.fullmatch(r'(?:to|from)', words[i - 1], _F) and _ROUTE.search(t):
        i -= 1
    out = _tidy(' '.join(words[i:]))
    m = re.match(r'^.{6,},\s+(?:the|our|a)\s+(.{4,})$', out, _F)
    if m and _is_service(m.group(1)) and not _is_service(re.sub(r'\bshipping\s+line\b', '', out[:m.start(1)], flags=_F)):
        out = m.group(1)
    if not re.search(r"[A-Za-z]{2}|\b[A-Za-z]/[A-Za-z]\b|\b(?:20|40|45)\b|\b\d{1,3}\s*t\b|\bk\d\b|\bd/o\b|\bb/l\b|\bdo\b", out, _F):
        return ''
    if len(out.split()) <= 2 and _is_service(out + ' charges'):
        m = re.search(r'\b' + re.escape(out) + r'\s+(charges?|fees?|surcharges?)\b', whole, _F)
        if m and not re.search(r'(?:charge|fee)s?$', out, _F):
            out += ' ' + m.group(1).lower()                          # "Port charges are RM 285": "Port charges", not "Port"
    return out


_AFTER = re.compile(r"^\s*(?:,?\s*(?:only|nett?\.?|sahaja))*\s*,?\s*(?:\(?ringgit[^)]*\)?\s*)?(?:is\s+)?(?:for|to|covering|being|as|on|untuk|bagi)\s+(?P<w>.+)$", _F)
_CUT = re.compile(r"\s*(?:[,;]\s|\s[-–]\s|\s(?=which\b|that\s+(?:includes?|covers?)\b)|(?<!all)(?<!all\sin)\s(?=inclusive\b|including\b|incl\b|includes?\b|covering\b|excluding\b|exclusive\b|not\s+incl|subject\s+to\b|valid\b|termasuk\b|tidak\b|will\s+be\b|shall\s+be\b|is\b|are\b|and\s+(?:the|we|our)\b|as\s+per\b|provided\b|if\b|when\b))", _F)


def _what_after(tail):
    tail = re.sub(r"^\s*\([^()]*\b(?:hundred|thousand|ringgit|ribu|ratus)\b[^()]*\)", ' ', tail, flags=_F)      # "RM 34,500.00 (Thirty-Four Thousand …) for the relocation works"
    r_ = re.match(r"^\s*(?:is|are|goes\s+to)\s+(?:for\s+)?(?:the\s+)?(?P<w>[A-Za-z][^,.;]{3,80})", tail, _F)
    if r_ and _is_service(r_.group('w')) and not re.match(r'(?:per|nett?|inclusive|including|excl|subject|valid|for|not|based|the\s+same)\b', r_.group('w'), _F):
        return _tidy(r_.group('w'))                                  # "The remaining RM 6,000 is trucking and customs at both ends"
    return _after_words(tail)


def _after_words(tail):
    w_ = re.match(r"^\s*(?:nett?\s*)?(?:,\s*|\s(?:with|using|by|guna|pakai)\s+(?:a\s+|an\s+|the\s+)?)(?P<w>[^,.;()]{4,50}?)\s*(?:[.;,]|$)", tail, _F)
    if w_ and _is_service(w_.group('w')) and not _amounts(w_.group('w')) and not re.search(r'\b(?:incl\w*|excl\w*|not|included|subject|valid|only|if|and|or|will|is|are|be)\b', w_.group('w'), _F):
        return _tidy(w_.group('w'))                                  # "RM 1,180 nett, 10 ton lorry", "RM 1,250 with tailgate lorry"
    """"RM 3,500 per trip for delivery from A to B using 10 ton lorry, inclusive of …" -> "delivery from A to B using …"."""
    tail = re.sub(r"^\s*(?:will|shall|to)\s+be\s+(?:imposed|charged|added|levied|applicable|billed|payable)\s+(?=for|on)", ' ', tail, flags=_F)
    m = _AFTER.match(tail) or re.match(r"^\s*(?:nett?\s*)?[-–:=]\s*(?P<w>[A-Za-z].+)$", tail, _F)
    t = m.group('w') if m else ''
    if not t:
        m2 = re.match(r"^\s*,?\s*(?P<w>(?:nett?\s*,?\s*)?(?:all[\s-]*in(?:clusive)?|door[\s-]*to[\s-]*(?:door|port|site)|lump\s*sum|ex\s+[A-Z]|from\s+\w).*)$", tail, _F)
        t = m2.group('w') if m2 else ''
    if not t:
        m3 = re.search(r"\b(?:for|untuk|bagi)\s+(?P<w>(?!your\b|\d+\s*(?:days?|months?)|any\b).+)$", tail, _F)
        t = m3.group('w') if m3 and _is_service(m3.group('w')[:80]) else ''
    if not t:
        return ''
    c = _CUT.search(t)
    while c and re.match(r'\s*,\s*(?:\w+ing\b|and\b)', t[c.start():], _F) and _is_service(t[c.end():c.end() + 40]):
        c = _CUT.search(t, c.end())                                  # "loading, transporting and unloading of 4 coils"
    if c and c.start() > 2:
        t = t[:c.start()]
    t = re.sub(r"^(?:the|a|an|this|your|above|subject|said|our|whole\s+of)\s+", '', _tidy(t), flags=_F)
    t = re.sub(r"^(?:above|subject|said|mentioned|captioned)\s+", '', t, flags=_F)
    if re.fullmatch(r'(?:(?:above|this|the|said|same|subject|job|jobs|shipment|works?|account|reference|perusal|each|all|your|consideration|approval|\d+\s*(?:days?|hours?))\s*)+', t, _F):
        return ''
    return t[:140]


# ── what a price covers, and what it does not ───────────────────────────────────────────────────────────────────────
_COV = re.compile(r"\b(?:(?<!not )(?<!not be )inclusive\s+of\s+(?!sst|gst|tax)|(?<!not )(?<!not be )(?<!all )(?<!all-)inclusive\s+(?:of\s+)?(?!sst|gst|tax)|(?<!not )including\s*:?\s+|(?<!not )(?:which\s+|that\s+)?(?:already\s+)?includes?\s*:?\s+(?!sst)|(?<!not )included\s*:\s*|covering\s+|(?<!not )covers\s+|consists?\s+of\s+|compris(?:es|ing)\s+|incl\.?\s+(?!sst|gst|tax|of\s+sst)"
                  r"|(?<!not )tak(?:es|ing|en)\s+care\s+of\s+|(?<!tidak )(?<!belum )termasuk\s+(?!sst|cukai|dalam)|scope\s*(?:of\s+works?)?\s*(?:covers?|includes?|is)?\s*:\s*|made\s+up\s+of\s+)(?P<w>.+)$", _F)
_NOT = re.compile(r"\b(?:exclusions?(?=\s*:)|not\s+(?:inclusive\s+of|including|include[sd]?|covering|cover(?:ed)?)|exclud(?:es?|ing|ed)|exclusive\s+of|(?:tidak|belum|tak|tdk|x)\s+termasuk|kecuali|does\s+not\s+(?:include|cover)|do\s+not\s+(?:include|cover)|without)\s*:?\s+(?P<w>.+)$", _F)
_BY_OTHERS = re.compile(r"^\W*(?P<w>[A-Za-z][^.:;]{2,80}?)\s*:?\s*(?:(?:is|are|will\s+be|shall\s+be|to\s+be|should\s+be|must\s+be)\s+)?(?:(?:arranged|provided|done|handled|carried\s+out|supplied|prepared|borne|undertaken|taken\s+care\s+of)\s+)?"
                        r"(?:by\s+(?:the\s+)?(?:others?|consignee|customer|client|buyer|receiver|shipper|hirer|renter|charterer|your(?:\s+(?:side|good\s*selves|end|company|team|own))?|yourself|yourselves|you|boiler\s*mech|site|site\s+team)|on\s+your\s+(?:side|end)|(?:collected|collect|payable|recovered|charged|billed)\s+(?:from|to|at|by)\s+(?:the\s+)?(?:consignee|receiver|buyer|importer)|under\s+(?:your|(?:the\s+)?(?:shipper|consignee|customer|client|buyer|receiver)(?:['’]s|s['’]?)?)\s+(?:own\s+)?(?:scope|arrangement|account|care|side)|oleh\s+pihak\s+(?:tuan|puan|anda|penerima))\b", _F)
_YOU_DO = re.compile(r"^\W*(?:(?:please|pls|kindly|you\s+(?:need|have)\s+to|you\s+(?:will|must|should|may)|customer\s+(?:to|must|need\s+to))\s+(?:help\s+to\s+)?(?:arrange|provide|prepare|supply)\s+(?:your\s+own\s+|own\s+|for\s+|the\s+)?(?P<w>[A-Za-z][^.:;,]{2,60}?)(?:\s+(?:yourself|yourselves|on\s+your\s+own|at\s+(?:site|both\s+ends?)|ya|lah))*"
                     r"|(?P<w2>[A-Za-z][^.:;,]{2,60}?)\s+(?:you|u|customer|your\s+side)\s+(?:will\s+|need\s+to\s+|have\s+to\s+|to\s+)?(?:arrange|provide|prepare|supply|settle|pay|bear|bayar|tanggung|sediakan)(?:\s+(?:yourself|yourselves|own|on\s+your\s+own|ya|lah))*)\W*$", _F)
_NOT_INCL_END = re.compile(r"^\W*(?P<w>[A-Za-z][^.:;]{2,90}?)\s*(?:,\s*if\s+any\s*,?\s*)?(?:(?:is|are|was|were)\s+)?(?:not\s+(?:included|covered|inclusive|provided|part\s+of)|excluded|extra|tidak\s+termasuk)\b", _F)
_STOP_LIST = re.compile(r"\s*(?:\.\s|;|\bbut\b|\bhowever\b|\bexclud|\bnot\s+incl|\bnot\s+cover|\bexclusive\b|\bsubject\s+to\b|\bvalid\b|\btidak\b|\bkecuali\b|\bprice\b.*$|\bat\s+(?:RM|USD|MYR)\b|(?:RM|USD|MYR)\s*\d|\bwhich\b|\bwill\s+be\b|\bfor\s+your\b|=)", _F)


def _list(t):
    t = re.sub(r'\s+', ' ', str(t or '')).strip(' .;:')
    c = _STOP_LIST.search(t)
    if c:
        t = t[:c.start()] if c.start() > 1 else ''
    parts = re.split(r'\s*(?:,|;|\+|&|/(?=\s)|\band\b|\bdan\b|\bserta\b|\bplus\b|\bas\s+well\s+as\b|\btogether\s+with\b)\s*', t, flags=_F)
    out = []
    for p in parts:
        p = re.sub(r"^(?:the|all|any|a|an|our|also|other|of|charges?\s+for|cost\s+of|caj|upah)\s+", '', p.strip(" .;:()'\""), flags=_F)
        p = re.sub(r"\s+(?:if\s+any|charges?\s+only|only|etc\.?)$", '', p, flags=_F).strip()
        if 1 < len(p) <= 60 and re.search(r'[A-Za-z]{2}|[A-Za-z]/[A-Za-z]|[A-Z]\d', p) and not re.fullmatch(r'(?:etc|others?|so\s+on|dll|lain-lain|sst|gst|tax|everything|above|below)\.?', p, _F):
            p = p[:1].upper() + p[1:]
            if p.lower() not in [x.lower() for x in out]:
                out.append(p)
    return out[:16]


def covers(s):
    """What the price includes, from "inclusive of …", "which includes …", "the scope covers …", "… are included"."""
    s = str(s or '')
    m = re.search(r'\ball[\s-]*in(?:clusive)?\s*\((?P<w>[^()]{4,140})\)', s, _F)
    if m and _is_service(m.group('w')) and not _amounts(m.group('w')) and not re.search(r'\bexcl|\bnot\b', m.group('w'), _F):
        return _list(m.group('w'))                                   # "RM 14,950 all in (toll, permit, police escort)"
    m = _COV.search(s)
    if m:
        return _list(m.group('w'))
    m = re.search(r"[(,;]\s*(?P<w>[A-Za-z][A-Za-z /&]{2,50}?)\s+(?:is\s+|are\s+|all\s+)?(?:already\s+)?(?<!not )(?:included|inclusive|incl\.?|termasuk)\s*(?=[).,;]|$)", s, _F)
    if m and not re.search(r'\b(?:not|rates?|prices?|sst|tax|quotation|tidak)\b', m.group('w'), _F) and _is_service(m.group('w')):
        return _list(m.group('w'))                                   # "RM 890 per container (round trip, toll included)"
    m = re.match(r'^\W*(?P<w>[A-Za-z][^.:;]{2,90}?)\s+(?:are|is)\s+(?:already\s+)?(?:included|inclusive|covered)\b(?!\s+(?:sst|tax))', s, _F) \
        or re.match(r'^\W*(?P<w>[A-Za-z][^.:;]{2,60}?)\s+(?:(?<!not )included|(?<!tidak )termasuk)\W*$', s, _F)
    if m and not re.search(r'\b(?:rates?|prices?|quotation|above|sst|tax|not)\b|^\W*(?:(?:all|the|our|these|said)\s+)*charges?\W*$', m.group('w'), _F):
        return _list(m.group('w'))
    return []


def leaves_out(s):
    """What it does not: "not inclusive of overtime …", "Loading and unloading are by others", "Storage not included"."""
    s = re.sub(r'\s+', ' ', str(s or ''))
    out = []
    m = _NOT.search(s)
    if m and not re.match(r'(?:any\s+)?(?:further\s+)?(?:notice|prior|doubt)', m.group('w'), _F):
        out = _list(m.group('w'))
    if not out:
        m = re.search(r"\b(?:but|except|while|however|tapi|kecuali)\s+(?:the\s+)?(?P<w>[A-Za-z][A-Za-z /&]{1,50}?)\s+(?:is|are|will\s+be)?\s*(?:not(?=\W*$)|not\s+(?:included|inclusive|covered)|excluded|extra(?=\W*$)|tak\s+termasuk|tidak\s+termasuk)", s, _F)
        if m:
            return _list(m.group('w'))                               # "… are included in the price, but DGC is not."
        m = next((y for c in ([s] + re.split(r'[,;]\s+', s)) if not re.search(r'\d', c) or c is s for y in [_YOU_DO.match(c)] if y), None)
        w = (m.group('w') or m.group('w2')) if m else ''
        if w and _is_service(w) and not re.search(r'\b(?:price|rate|quotation|payment|invoice|confirm\w*|cheque|order|po)\b', w, _F):
            return _list(re.sub(r"\s+(?:at\s+)?both\s+(?:sides?|ends?)$", '', w, flags=_F))
        m = _BY_OTHERS.match(s) or _NOT_INCL_END.match(s)
        if m:
            w = re.sub(r'\b(?:please\s+(?:note|be\s+informed)(?:\s+that)?|note\s+that|kindly\s+note(?:\s+that)?|all)\b\s*', '', m.group('w'), flags=_F)
            w = re.sub(r"\s*,?\s*if\s+any\s*,?\s*$", '', w, flags=_F)
            if not re.search(r'\b(?:price|rate|quotation|payment|invoice|confirm\w*|cheque|order)\b', w, _F) and len(w) <= 80:
                out = _list(w)
    return [x for x in out if not re.fullmatch(r'(?:sst|gst|tax|service\s+tax)(?:\s*\(?\d+(?:\.\d+)?\s*%\)?)?', x, _F)]


# ── the fees of a sentence ──────────────────────────────────────────────────────────────────────────────────────────
_SEP = re.compile(r"\s*(?:\bas\s+well\s+as\b|\btogether\s+with\b|\balong\s+with\b|\bfollowed\s+by\b|;|,(?!\d{3}\b)|\s\+\s|\band\b|&|\bplus\b|\bor\b|\batau\b|\bdan\b|\bwhile\b|\bwhereas\b|\bthen\b|\s/\s|\.\s|\bmanakala\b)\s*", _F)
_COUNTED = re.compile(rf"^\s*[x×*]\s*(?P<q>\d{{1,3}}(?:\.\d+)?)\s*(?P<u>{UNIT_WORD})?", _F)
_FOR_N = re.compile(rf"^\s*(?:\(?\s*(?:for|based\s+on|untuk|selama)\s+)(?P<q>\d{{1,3}}(?:\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten)\s*(?P<u>{UNIT_WORD})\b", _F)
_MIN_N = re.compile(rf"\bmin(?:imum)?\.?\s*(?:charge(?:able)?|tonnage|quantity|qty|weight|volume)?\s*(?:of|is|:|-|at)?\s*(?P<q>{NUM})\s*(?P<u>cbm|m3|m³|w\s*/\s*m|wm|rt|frt|tons?|tonnes?|mt|kgs?|hours?|hrs?|days?|trips?|tan|jam)\b", _F)
_IF = re.compile(r"\bif\b|\bwhen\s+(?:required|needed|applicable|incurred)|\boptional\b|\bshould\s+(?:there|the|any|you|it|we)\b|\bkalau\b|\bin\s+case\b|\bany\s+(?:additional|extra|delay|further)|\bexceed|\bmore\s+than\b|\bjika\b|\bsekiranya\b|\bsubsequent\s+(?:day|hour)|\bthereafter\b|\bbeyond\b|\bafter\s+(?:the\s+)?(?:first\s+)?\d+|\bfree\b.{0,20}\b(?:days?|hours?)\b"
                 r"|\blebih\s+(?:dari|daripada)\b|\bweekend|\bpublic\s+holiday|\bnight\s+(?:job|shift|works?|delivery|trip)|\bafter\s+(?:office|working)\s+hours?", _F)
_TIMED = re.compile(r'over\s*time|lebih\s+masa|storage|detention|demurrage|waiting|standby|stand-by|menunggu|simpanan|re-?delivery|cancel|aborted|futile|^(?:any\s+)?(?:additional|extra)\s+(?:day|hour|trip|stop|drop|night)', _F)
_ADDRESS = re.compile(r'\b(?:jalan|jln|lot\s+\d|taman|kawasan|perindustrian|industrial\s+(?:park|area)|seksyen|section\s+\d|floor|level\s+\d|suite|p\.?\s*o\.?\s*box|postcode|selangor|address|alamat)\b', _F)
_OPT = re.compile(r"^\W*(?P<o>(?:option|opsyen|alternative|plan|choice)\s*(?:\d|[a-d])\b|(?:1st|2nd|3rd|first|second|third)\s+option|alternatively)\s*[:\-–.)]*\s*", _F)
_SIZE = r"\W*(?:\+|above|below|up\s+to|>|<|over|min\.?)?\s*(?:\d+\s*[-–]\s*)?\d{1,5}\s*-?\s*(?:kgs?|tons?|tonnes?|t|cbm|m3)(?:\s+(?:lorry|truck|and\s+above|above|up))?\W*"
_HEADLIKE = re.compile(r"^(?P<h>[^:]{3,80}):\s*(?P<r>\S.*)$")


def _unit(tail):
    """(unit words, end of the unit in the tail) after a price: "/trip", "per W/M", "each", "lump sum", "nett"."""
    m = _LS.match(tail) or re.match(r'^\s*(?:nett?\s*)?(?:/\s*)?lot\b', tail, _F)
    if m:
        return 'lump sum', m.end()
    m = _PER.match(tail)
    if m:
        u = m.group('u')
        end = m.end()
        if m.group('or') or m.group('hi'):
            u = 'w/m'
        th = re.match(r'\s*,?\s*or\s+(?:any\s+)?part\s+(?:thereof|of\s+(?:it|a\s+\w+))', tail[end:], _F)
        if th:
            end += th.end()                                           # "RM 3,600.00 per day or part thereof"
        n = re.match(rf"\s*(?:/\s*|per\s+)(?:{UNIT_WORD})\b", tail[end:], _F)   # "per day per lorry": per day, the rest is said
        return u, end + (n.end() if n else 0)
    m = re.match(r'^\s*(?:for\s+|untuk\s+)?(?:1|one|satu)\s+(?P<u>trips?|jam|hours?|hrs?|days?|hari|sets?|units?|lots?|perjalanan)\b', tail, _F)
    if m:
        return m.group('u'), m.end()
    m = re.match(r'^\s*(?P<u>w\s*/\s*m|wm|rt|cbm|m3|kgs?|trips?|days?|hours?|sets?|shpt|shipment|container)\b(?!\s*(?:\d|[a-z]{3,}))', tail, _F)
    if m:
        return m.group('u'), m.end()
    m = _EACH.match(tail)
    if m:
        w = m.group(0).strip().lower()
        return ('trip' if re.search(r'hala|trip|way', w) else 'hour' if 'jam' in w else 'day' if 'hari' in w else 'each'), m.end()
    m = re.match(r'^\s*(?:nett?\.?|only|sahaja)\b', tail, _F)
    if m:
        u, e = _unit(tail[m.end():])
        return u, m.end() + e
    return '', 0


def _is_service(t):
    return bool(SERVICE.search(t or ''))


def _a_fee(t):
    """1D72 · a fee with a name of its own ("Depot gate charge", "Port dues"), whatever stands before it in the sentence"""
    import fee_map
    return bool(fee_map.classify(t or '').types)


_HELD = '\u201a'                 # a comma inside brackets ("the crane (45 ton, 1 day)") does not end the fee's words


_LIST = r'(?:\s*,\s*|\s*,?\s*(?:and|&|dan)\s+)'
_MONEY = r'(?:(?:%s)\s*%s)' % (CUR, NUM)
_ITEM = r'(?:an?\s+|the\s+|each\s+)?[\w\'’\-./]+(?:\s+(?!and\b|dan\b|is\b|are\b|respectively)[\w\'’\-./]+){0,3}'
_RESP_AFTER = re.compile(r'^(?P<l>.*?)\s+(?:is|are|at|of|will\s+be|ialah|adalah|quote|charge|offer)\s+(?P<p>%s(?:%s%s)+)(?P<u>\s*(?:/|per\s+)[\w/]+)?\s+(?:for|untuk)\s+(?P<i>%s(?:%s%s)+?)\s*,?\s*respectively\b' % (_MONEY, _LIST, _MONEY, _ITEM, _LIST, _ITEM), _F)
_RESP_BEFORE = re.compile(r'^(?P<l>.*?)\s+(?:for|untuk)\s+(?P<i>%s(?:%s%s)+?)\s+(?:is|are|at|will\s+be|ialah|adalah)\s+(?P<p>%s(?:%s%s)+)(?P<u>\s*(?:/|per\s+)[\w/]+)?\s*,?\s*respectively\b' % (_ITEM, _LIST, _ITEM, _MONEY, _LIST, _MONEY), _F)


def _respectively(s):
    """1D12 · "Haulage is RM 650 and RM 980 for a 20GP and a 40HC respectively" → each price with its own size, or None."""
    if 'respectively' not in s.lower():
        return None
    m = _RESP_AFTER.match(s) or _RESP_BEFORE.match(s)
    if not m:
        return None
    prices = re.findall(_MONEY, m.group('p'), _F)
    items = [re.sub(r'^(?:an?|the|each)\s+', '', x.strip(), flags=_F) for x in re.split(_LIST, m.group('i'), flags=_F) if x and x.strip()]
    if len(prices) != len(items) or len(prices) < 2:
        return None
    lead = m.group('l').strip(' ,')
    name = (lambda i: '%s (%s)' % (lead, i)) if strip_words(lead) else (lambda i: i)      # "We quote RM 650 and RM 980 for the 3 ton and the 10 ton lorry respectively"
    return ['%s is %s%s' % (name(i), p, m.group('u') or '') for i, p in zip(items, prices)], s[m.end():].strip(' .;,')


def fees_of(s, ctx=None, bare=False):
    each = _respectively(str(s or ''))
    if each:
        return [f for x in each[0] + ([each[1]] if priced(each[1]) else []) for f in fees_of(x, ctx, bare)]
    s = re.sub(r"\((?=\d)(?![^()]*\b(?:%s)\s*\d)[^()]{3,60}\)" % CUR, lambda m: m.group(0).replace(', ', _HELD + ' '), str(s or ''))
    back = lambda v: v.replace(_HELD, ',') if isinstance(v, str) else [back(x) for x in v] if isinstance(v, list) else v
    return [{k: back(v) for k, v in f.items()} for f in _fees_of(s, ctx, bare)]


def _all_of(out, v):
    """1D06: v is the total of two or more fees said before it ("haulage RM 1,020 plus 18% fuel surcharge, total RM 1,203.60"), not the last one's."""
    mine = [f for f in out if not f.get('role')]
    if len(mine) < 2:
        return False
    money_ = sum(f['v'] * (f.get('qty') or 1) for f in mine if not f.get('pct'))
    return abs(money_ * (1 + sum(f['v'] for f in mine if f.get('pct')) / 100) - v) < .02 or abs(money_ - v) < .02


def _fees_of(s, ctx=None, bare=False):
    """The fees of one sentence -> [{name, v, cur, unit, qty, min, cond, note, pct, incl, lump, total, opt, alt, amount, anon}].
    ctx: {'heading': the words of the line above, 'subject': what the message is about}."""
    ctx = ctx or {}
    s = re.sub(r'\s+', ' ', str(s or '')).strip()
    opt = ''
    m = _OPT.match(s)
    if m:
        opt, s = m.group('o'), s[m.end():]
    am = _amounts(s, bare)
    if not am:
        return []
    out, base = [], ''
    head = ''
    start = 0
    alt_or, carry, instead = False, '', False
    for i, t in enumerate(am):
        nxt = am[i + 1]['a'] if i + 1 < len(am) else len(s)
        lead_raw = s[start:t['a']]
        tail = s[t['b']:nxt]
        # ── what is not a fee ──
        role = ''
        if t['pct']:
            if re.search(r'\b(?:sst|gst|vat|tax|cukai|deposit|payment|advance|down\s*payment|upon|humidity|discount)\b', lead_raw[-40:] + ' ' + tail[:22], _F) and not re.search(r'\bdiscount\b', lead_raw[-40:] + ' ' + tail[:22], _F) and not re.match(r'\s*(?:[a-z]+\s+){1,2}(?:fees?|surcharges?|charges?)\b', tail, _F) or t['v'] >= 100:
                role = 'skip'
            elif re.match(r'\s*of\s+(?:the\s+|our\s+)?(?:total|whole|overall|amount|cost)', tail, _F):
                role, carry = 'skip', strip_words(lead_raw)          # "sea freight is 60% of the total, i.e. RM 9,000 out of RM 15,000"
            elif not _is_service(lead_raw) and not _is_service(tail[:40]) or re.search(r'\b(?:increas|decreas|reduc|rais|adjust(?!ment))\w*\s+(?:by\s+|of\s+)?$', lead_raw, _F):
                role = 'skip'
        elif _TAX.search(s[:t['a']][-40:]) and not re.search(r'[a-z]{3,}', re.sub(r'\b(?:is|are|at|of|will|be|equals?|rm|myr|amount\w*|to|charged|sebanyak)\b', '', re.split(r'(?:sst|gst|vat|tax|cukai)\b', s[:t['a']], flags=_F)[-1], flags=_F), _F):
            role = 'tax'
        elif _MIN.search(lead_raw):
            role = 'min'
        elif re.search(r'\bfrom\s*$|\bdari(?:pada)?\s*$', lead_raw, _F) and re.match(r'\s*(?:to|kepada|ke)\s+(?:only\s+)?(?:%s)?\s*\d' % CUR, s[t['b']:], _F):
            role = 'old'                                             # "we can reduce the transport from RM 2,930 to RM 2,780 per trip"
            carry = strip_words(re.sub(r'\b(?:(?:has|have|had)\s+been\s+|is\s+|was\s+|will\s+be\s+|can\s+(?:be\s+)?)?(?:increas|decreas|reduc|rais|adjust|revis|chang|lower|naik|turun|drop)\w*\s*(?:from|dari(?:pada)?)\s*$|\s*(?:from|dari(?:pada)?)\s*$', '', lead_raw, flags=_F))
            carry = _tidy(re.sub(r'^(?:increas|decreas|reduc|rais|adjust|revis|chang|lower)\w*\s+(?:the\s+|our\s+)?', '', carry, flags=_F))
        elif was_normal(lead_raw, s[t['b']:]):
            role = 'old'                                             # 1D12: "Our normal rate for a 40ft trailer … is RM 2,630 per trip; however … to RM 2,280"
            carry = _tidy(strip_words(re.sub(r'^.*?\b(?:rates?|prices?|charges?|tariffs?)\s+(?:for|of|on)?\s*', '', re.sub(r'\s*\b(?:is|are|at|of|:)\s*$', '', lead_raw), flags=_F)))
            instead = True
        elif _OLD.search(lead_raw) or re.match(r'\s*\(?(?:previously|old\s+(?:rate|price)|before(?!\s+(?:\d|sst|gst|tax|discount)))\b', tail, _F) and not out and not re.match(r'\s*\([^()]*\d[^()]*\)', s[t['b']:]):
            role = 'old'
        elif out and out[-1].get('unit') and out[-1]['v'] > 0 and re.search(r"\b(?:therefore|thus|hence|so|which\s+(?:makes|gives|is)|making(?:\s+it)?|giving|i\.?e\.?|jadi)\b\s*,?\s*(?:an?\s+)?(?:total\s*(?:of|is)?\s*)?$", lead_raw, _F) \
                and abs(t['v'] / out[-1]['v'] - round(t['v'] / out[-1]['v'], 3)) < 1e-6 and t['v'] > out[-1]['v']:
            role = 'amount'
            if out[-1]['qty'] is None:
                out[-1]['qty'] = round(t['v'] / out[-1]['v'], 3)
        elif _VALUE.search(lead_raw) and not re.search(r'\b(?:fee|charges?|freight|transport)\b[^,;]{0,12}$', lead_raw, _F):
            role = 'skip'
        elif out and _EQ.search(lead_raw) and not (re.match(r'[\s,;]*(?:whereas|while|whilst|and|but|manakala|dan)\b', lead_raw, _F) and _is_service(strip_words(_EQ.sub('', lead_raw)))) and not _all_of(out, t['v']) and (not re.search(r'=\s*$', lead_raw) or not strip_words(re.sub(r'=\s*$', '', lead_raw)) or re.search(r'[x×*]\s*\d', lead_raw)):
            role = 'amount'
        elif re.search(r"\b(?:unable|not\s+able|cannot|can\s*not|can'?t|couldn'?t|could\s+not|regret|difficult|impossible|tak\s+(?:boleh|dapat)|tidak\s+dapat)\b[^.;]{0,60}\b(?:match|meet|accept|do|agree|achieve|offer|give|reach|beri|bagi|terima)\b[^,;.\d]{0,24}$", lead_raw, _F):
            role = 'skip'                                            # "we are unable to match RM 4,000"
        elif re.match(r'\s*(?:nett?\s*)?\(\s*(?:%s)?\s*%s\s*\+\s*(?:\d+(?:\.\d+)?\s*%%\s*)?(?:sst|gst|service\s+tax|tax)' % (CUR, NUM), s[t['b']:], _F):
            role, carry = 'skip', strip_words(lead_raw)               # "RM 3,564.00 (RM 3,300.00 + 8% SST)": the price is in the brackets
        elif out and not out[-1].get('role') and out[-1].get('unit') and re.fullmatch(r'[\s,;:=–-]*', lead_raw) and t['v'] > out[-1]['v'] > 0 and round(t['v'] / out[-1]['v'], 4) in [float(n) for n in re.findall(r'(?<![\w.])\d{1,4}(?![\w.])', out[-1]['lead'])]:
            role = 'amount'                                           # "Steel structure, 6 trips, RM 2,200.00 per trip, RM 13,200.00"
            out[-1]['qty'] = out[-1]['qty'] or round(t['v'] / out[-1]['v'], 4)
        elif out and re.search(r'\b(?:normal|market|list|standard|published)\s+(?:price|rate|charge)s?\s*(?:is|was|:|of)?\s*$', lead_raw, _F):
            role = 'old'                                             # "a special rate of RM 210/CBM (normal rate RM 235/CBM)"
        elif re.search(r'\bout\s+of\s*$', lead_raw, _F):
            role = 'skip'
        elif re.match(r'\s*(?:->|→|=>|»|–>)\s*(?:%s)?\s*\d' % CUR, s[t['b']:], _F):
            role, carry = 'old', strip_words(lead_raw)               # "Example Town: RM 780 -> RM 820"
        elif re.search(r"\b(?:your|the|our)\s+(?:p\.?\s*o\.?|purchase\s+order|invoice|cheque|payment)\b[^;]{0,70}\b(?:for|of|amounting\s+to|worth)\s*$", lead_raw, _F):
            role = 'skip'                                            # "your PO 45… dated … for RM 3,200.00"
        elif re.search(r'\b(?:increas|decreas|reduc|rais|adjust(?!ment))\w*\s+(?:by\s+|of\s+)?$', lead_raw, _F) and (t['pct'] or re.match(r'\s*(?:to|menjadi)\b', tail, _F)):
            role, carry = 'skip', strip_words(re.sub(r'\b(?:will\s+be\s+|is\s+|has\s+been\s+)?(?:increas|decreas|reduc|rais|adjust(?!ment))\w*\s+(?:by\s+|of\s+)?$', '', lead_raw, flags=_F))      # "Example Town increase RM 50 to RM 1,250/trip"
        elif re.search(r'\bwaiv\w*\b[^,;.]{0,60}$|\bdiscount\b[^,;.]{0,24}\b(?:on|from|off)\s+(?:the\s+|our\s+)?(?:total|amount|price|quoted|original)\b[^,;.]{0,30}$', lead_raw, _F):
            role = 'skip'                                            # "agreed to waive the detention of RM 1,400", "5% discount on the total amount of RM 9,000"
        elif re.search(r'\byour\s+(?:target\s+|budget\s+|offered\s+)?(?:price|rate|budget|offer)\b[^,;]{0,12}$', lead_raw, _F) or re.search(r'\b(?:therefore|thus|hence|so)\b[^,;]{0,25}$', lead_raw, _F) and re.search(r'\bcargo\b|\bshipment\b', lead_raw, _F):
            role = 'skip'                                            # "Your price RM 2,300 is too low"; "your cargo of 8 CBM would therefore cost …"
        elif out and not out[-1].get('role') and re.search(r'\b(?:meaning|means|which\s+is|that\s+is|i\.?e\.?|equivalent\s+to|or|making\s+it)\s*,?\s*$', lead_raw, _F) and re.match(r'\s*(?:each|per|/)', tail, _F) \
                and not out[-1]['unit'] and 0 < t['v'] < out[-1]['v'] and abs(out[-1]['v'] / t['v'] - round(out[-1]['v'] / t['v'])) < 1e-6 and re.search(r'\btotal|\ball\b|\bfor\s+\d', s[:t['a']], _F):
            role = 'each'                                            # "Total for all 3 deliveries is RM 4,200, meaning RM 1,400 each"
        elif out and re.search(r'\(\s*$', lead_raw) and re.match(r'\s*(?:each|per|/)', tail, _F):
            role = 'each'                                            # "RM 28,000 for all 4 trips (RM 7,000 each trip)"
        elif out and not carry and re.fullmatch(r'\s*(?:to|until|up\s+to|[-–~]|hingga)\s*', lead_raw, _F):
            role = 'range'
        elif out and out[-1].get('unit') and t['v'] > 0 and any(abs(float(n.replace(',', '')) * out[-1]['v'] - t['v']) < 0.01 for n in re.findall(NUM, lead_raw) if float(n.replace(',', '')) > 1):
            role = 'amount'                                          # "RM 1.85 per kg based on 2,500 kg = RM 4,625.00"
        elif out and re.fullmatch(r'\s*\(\s*(?:approx\.?|equivalent(?:\s+to)?|or|=|about)?\s*', lead_raw, _F) and t['cur'] and t['cur'] != out[-1].get('cur'):
            role = 'skip'                                            # "USD 100 (RM 440)": the same money
        if role:
            if role == 'old' and not out:
                out.append({'name': 'Before', 'v': abs(t['v']), 'role': 'old', 'anon': False, 'tail': ''})
            if role == 'min' and out:
                out[-1]['min'] = abs(t['v'])
            elif role == 'amount' and out:
                out[-1]['amount'] = abs(t['v'])
            elif role == 'each':
                out[-1]['note'] = '%s %s each' % ({'MYR': 'RM'}.get(t['cur'], t['cur']) or 'RM', format(abs(t['v']), ',.2f'))
            elif role == 'min':
                out.append({'name': 'Minimum', 'v': abs(t['v']), 'role': 'min', 'anon': False, 'tail': ''})
            elif role == 'range':
                out[-1]['note'] = 'up to %s %s' % ({'MYR': 'RM'}.get(t['cur'], t['cur']) or 'RM', format(abs(t['v']), ',.2f'))
            elif role == 'tax':
                out.append({'name': 'SST', 'v': t['v'], 'role': 'tax', 'anon': False, 'tail': ''})
            if role in ('old', 'range') and out and not out[-1].get('unit'):
                u, _e = _unit(re.sub(r'^\s*\)', '', tail))
                if u:
                    out[-1]['unit'] = u
            start = t['b'] + _unit(tail)[1]
            if i + 1 == len(am) and out and not out[-1].get('role'):
                out[-1]['tail'] += ' ' + s[start:].lstrip(' )')      # "RM 2,250 per trip (previously RM 2,500) for the delivery …"
            continue
        close = re.match(r'\s*\)', tail) if re.search(r'\(\s*$', lead_raw) else None
        if close:                                                     # "one thousand two hundred ringgit (RM1,200) per trip"
            t['b'] += close.end()
            tail = tail[close.end():]
        # ── the unit, the quantity and the minimum after the price ──
        unit, e = ('%', 0) if t['pct'] else _unit(tail)
        if i + 1 < len(am) and re.match(r"\s*/\s*\d", tail) and re.search(r"\d", unit) and re.fullmatch(r'\s*(?:[-–:=@]|is|at|will\s+be)?\s*', tail[e:], _F) and re.search(r"\b\d{1,2}\s*-?\s*(?:'|ft|feet|footer|gp|hc|hq|tons?|t\b|tan)", lead_raw, _F):
            unit, e = '', re.match(r'\s*/\s*', tail).end()          # "20 footer - RM 770.00 / 40 footer - RM 2,300.00": the other size, not a unit
        if re.search(r'pax|person|man|men|worker|orang|unit|lorr|truck|crane|trailer', unit, _F):       # "RM 150/pax/day": per day for each
            u2 = re.match(r'^\s*(?:/\s*|per\s+)(?:%s)\s*(?:/\s*|per\s+)(?P<u>days?|hours?|hrs?)\b' % UNIT_WORD, tail, _F)
            if u2:
                unit = u2.group('u')
        lump = unit == 'lump sum'
        qty = amount = None
        mq = _COUNTED.match(tail[e:])
        while mq:
            qty = (qty or 1) * float(mq.group('q'))
            e += mq.end()
            mq = _COUNTED.match(tail[e:])
        mn = _FOR_N.match(tail[e:])
        if mn and not t['pct']:
            q = COUNT_WORD.get(mn.group('q').lower()) or float(re.sub(r'[^\d.]', '', mn.group('q')) or 0)
            if q and unit and re.sub(r's$', '', mn.group('u').lower()) == re.sub(r's$', '', unit.lower()):
                qty = q
                e += mn.end()
        rest = tail[e:]
        # ── the words before it ──
        lead, borne = lead_raw, False
        if alt_or:
            lead = re.sub(r'^\s*(?:or|atau)\b', '', lead, flags=_F)
        hm = None if out else _HEADLIKE.match(lead.strip())
        if hm and re.match(r"\W*(?:on|for|to)\s+(?:the\s+)?[\w'’]+(?:\s+\w+)?\s+account\b|\W*at\s+(?:actual\s+)?cost\b", hm.group('r'), _F) and _is_service(hm.group('h')):
            head, lead, borne = '', hm.group('h'), True              # "Fuel: on charterer's account (approx. RM 2,800.00 per day)"
        elif hm:                                                      # "Freight rate: Example Port C - USD 25/cbm, Example Port D - …"
            head = strip_words(hm.group('h'))
            lead = hm.group('r')
        elif not out and re.search(r':\s*$', lead):
            lead = re.sub(r':\s*$', '', lead)
        if out and start and not hm:
            # the end of the last price's own words, then this one's: ", documentation fee", "and customs clearance"
            seps = list(_SEP.finditer(lead))
            cov = _COV.search(lead)
            if out[-1]['anon']:                                       # "RM 5,000 as handling fee, RM 2,000 as documentation fee"
                hard = [x for x in seps if re.match(r'\s*[,;.]', x.group(0))]
                last = (hard or seps or [None])[-1]
            else:
                last = ([x for x in seps if x.start() > cov.start()] or [None])[-1] if cov else (seps or [None])[0]
            if last and not cov and len(seps) > 1 and not out[-1]['anon']:
                parts_ = re.split(r'\s*,\s+(?!\d{3}\b)', lead[last.end():])
                if len(parts_) == 2 and re.match(r'\W*(?:\d+|one|two|three|four|five)\s+[\w-]+\s+(?:are\s+|is\s+)?(?:required|needed|necessary|to\s+be\s+used)\W*$', parts_[0], _F) and _is_service(parts_[1]):
                    last = [x for x in seps if x.start() >= last.end()][0]          # "USD 1,900 per truck, 2 trucks required, customs USD 350"
            before = lead[:last.start()] if last else (lead if out[-1]['anon'] and not strip_words(lead) else '')
            own = lead[last.end():] if last else lead
            c_if = re.search(r'\b(?:if|should|when|kalau|jika)\b[^;.]*$', before, _F)
            if c_if and re.fullmatch(r'\W*(?:(?:we|there|it|then|will|shall|be|an?|add|plus|extra|additional|charge|charges|need|to|is|please|tambah)\W*)+', own, _F):
                before, own = before[:c_if.start()], c_if.group(0) + ' ' + own.strip() if re.search(r'\bthen\b', last.group(0), _F) is None else c_if.group(0) + ' then ' + own.strip()      # "if you want us to do the customs also then add RM 280"
            if before.strip():
                out[-1]['tail'] += before
            lead = own
        name = strip_words(lead)
        sib = t['weak'] and out and out[-1].get('weak') and name and re.fullmatch(r"[A-Za-z][\w' .&/-]{2,40}", name) and .25 <= t['v'] / max(out[-1]['v'], 1) <= 4 and re.search(r'(?:[,;&/]|\band\b|\bdan\b|\bif\b|\bkalau\b)\s*[^,;]*$', lead_raw, _F)
        fee_ = re.match(r'^\s*(?P<w>(?:[A-Za-z]+\s+){1,2}(?:fees?|surcharges?))\b', tail, _F)
        if fee_ and (t['pct'] or not name) and not re.match(r'\s*(?:per|and|or|plus|for|only|nett?|as|is|excl\w*|incl\w*|including|with|of|each)\b', tail, _F):
            name = _tidy(fee_.group('w'))                            # "… with 2% disbursement fee"
        if name and re.fullmatch(r'\d{1,3}\s*(?:t|tons?|tonnes?|tan)', name, _F):
            name += ' lorry'                                          # "3T: RM 520 / 5T: RM 1,180"
        elif name and re.fullmatch(r'[A-Z][a-z]{1,11}', name) and not _is_service(name) and re.search(r',\s*$', lead_raw) and not out and re.match(r'\s*(?:/\w+\s*)?(?:for|per|to|untuk|nett?)\b', tail, _F):
            name = ''                                                 # "Alex, RM 2.4k for the trailer"
        if instead and carry:
            name, carry, instead = carry, '', False
        if carry and not name:
            name, carry = carry, ''
        twin = bool(out and not out[-1]['anon'] and not t['pct'] and not name and re.fullmatch(r'\s*(?:&|/|and|dan)\s*', lead_raw, _F))      # "THC RM 550 & RM 380": one fee, two sizes
        if t['weak'] and (not _is_service(name) and not sib or _ADDRESS.search(s)):
            continue                                                  # a plain number that belongs to no fee
        if not t['cur'] and not t['pct'] and out and out[-1].get('cur') not in ('', 'MYR', None) and unit and unit == out[-1].get('unit'):
            t['cur'] = out[-1]['cur']                                 # "USD 0.95/kg + FSC 0.45/kg"
        n_x = re.search(r'(?:^|[\s(])(?P<q>\d{1,3}(?:,\d{3})+|\d{1,5}(?:\.\d+)?)\s*(?P<u>cbm|m3|kgs?|w/m|tons?|trips?|units?|days?)?\s*[x×]\s*$', lead, _F)
        if n_x and qty is None:                                     # "12 x RM 95 = RM 1,140"
            qty = float(n_x.group('q').replace(',', ''))
            if not unit:
                k_ = n_x.group('u') or next((m.group(2) for m in re.finditer(r'(\d+(?:\.\d+)?)\s*(cbm|m3|kgs?|w/m|tons?|trips?|containers?|days?)\b', s, _F) if float(m.group(1)) == qty), '')
                unit = k_.lower()
            name = strip_words(lead[:n_x.start()])
            if out and not out[-1].get('role') and abs(out[-1]['v'] - qty * t['v']) < .011:
                out[-1].update(amount=out[-1]['v'], v=t['v'], qty=qty, unit=out[-1]['unit'] or unit, lump=False, total=False)
                out[-1]['cur'] = out[-1]['cur'] or t['cur']
                start = t['b'] + e
                continue                                              # "LCL charges RM 2,046.00 (18.6 cbm x RM 110)": the rate and the quantity of that price
        n_q = re.search(r"(?:^|\s)(?P<q>\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:units?\s+(?:of\s+)?)?(?P<w>[a-z][\w\s-]{2,30}?)\s*(?:[x×@=:]|\bat\b)?\s*$", lead, _F)
        if n_q and qty is None or n_q and re.search(r'[x×]\s*$', lead):
            q = COUNT_WORD.get(n_q.group('q').lower()) or float(re.sub(r'\D', '', n_q.group('q')) or 0)
            if 1 < q <= 200 and not re.match(r'(?:tons?|tonnes?|mt|t\b|ft|feet|kgs?|cbm|m3|wheel|footer|options?|days?\s+free|hours?\s+free)', n_q.group('w'), _F) and (re.search(r'\bunits?\b|[x×]\s*$', lead[n_q.start():], _F) or unit in ('each', 'unit', 'lorry', 'person', 'crane', 'pax', 'man', 'trailer') or re.search(r'^\s*(?:/\s*|per\s+)(?:pax|person|man|worker)', tail, _F)):
                qty = q * (qty or 1)
        if re.fullmatch(r"\W*(?:lump\s*-?\s*sum|lumpsum|package|pakej|pukal|borong|all[\s-]*in(?:clusive)?|total\s+lump\s*sum|offer|flat|fixed|firm|basis|\s)+\W*", name, _F):
            name = ''                                                 # "our lump sum price of RM 47,300 for the shifting of …": the job is after it
        fee = {'name': name, 'v': t['v'], 'cur': t['cur'], 'unit': unit, 'qty': qty, 'min': None, 'cond': '', 'note': '', 'pct': t['pct'], 'incl': [], 'lump': lump, 'total': False,
               'opt': opt, 'alt': False, 'amount': amount, 'anon': not name, 'tail': '', 'weak': t['weak'], 'role': '', 'lead': lead_raw, 'head': head, 'at': t['b'], 'twin': twin, 'borne': borne}
        fee['calc'] = bool(n_x)
        fee['total'] = not n_x and (bool(TOTAL.search(re.sub(r'\btotal\s*(?:weight|volume|cbm|kgs?|of)?\s*:?\s*[\d,.]+\s*(?:kgs?|cbm|m3|mt|tons?|pkgs?|packages?|pallets?|units?|trips?|days?)?', '', lead_raw, flags=_F)))
                                      or bool(re.fullmatch(r'\W*(?:nett?|balance|payable|nett?\s+(?:amount|price|total))\W*', lead_raw, _F)))
        if alt_or:
            fee['alt'] = True
        # ── the words after it: "RM 950.00 (3 ton)", "for delivery from A to B …" ──
        par = re.match(r"^\s*\((?P<p>[^()]{2,60})\)", rest) or re.match(r"^\s*(?:for|untuk)\s+(?:a\s+|each\s+|the\s+)?(?P<p>(?:20|40|45)\s*(?:'|ft|feet|footer)?\s*(?:gp|hc|hq|dc|fr|ot)?(?:\s*containers?)?)(?=\s*(?:[,.;]|and\b|$))", rest, _F)
        if par and not re.search(r'\b(?:hundred|thousand|ribu|ratus)\b', par.group('p'), _F) and not re.match(r'(?:ringgit|est\b|approx|excl|incl|not\s|nett?\b|sst|before|after|subject|min|valid|\d+\s*(?:hours?|days?))', par.group('p').strip(), _F):
            fee['par'] = par.group('p').strip()
        if fee['twin'] and (fee.get('par') or out[-1].get('par')):
            fee['twin'] = False                                       # "MYR 400 (POL) and MYR 450 (POD)": two fees
        fee['tail'] = rest if i + 1 == len(am) else ''
        if i + 1 < len(am):
            fee['rest0'] = rest
        # "either A at … or B at …"
        alt_or = bool(i + 1 < len(am) and re.match(r"^[^,;.]{0,60}?\s(?:or|atau)\s", ' ' + rest + ' ', _F) and re.search(r'\b(?:or|atau)\b', rest, _F) and not re.search(r'\b(?:mt|ton|m3)\b', rest[:14], _F))
        start = t['b'] + e + (par.end() if fee.get('par') else 0)
        out.append(fee)
    fees = [f for f in out if not f.get('role')]
    boxes = [f for f in fees if f.get('par') and (re.fullmatch(_SIZE, f['par'], _F) or re.fullmatch(r"(?:20|40|45)\s*(?:'|ft|feet|footer)?\s*(?:gp|hc|hq|dc|fr|ot)?(?:\s*containers?)?", f['par'], _F))]
    # ── names, minimums, what each covers ──
    for k, f in enumerate(fees):
        if f['anon'] or f['total']:
            w = _what_after(f['tail'] or f.get('rest0', ''))
            c3 = re.match(r"^\s*(?P<w>[A-Z]{2,5}(?:\s+(?:fee|surcharge|charge))?)\s*(?:[+,;.]|\band\b|$)", f['tail'] or f.get('rest0', ''))
            if f['anon'] and not w and c3 and _is_service(c3.group('w')):
                w = c3.group('w')                                    # "+ USD 150 PSS + USD 30 AMS"
            if f['anon'] and not w and not f.get('par') and k == 0:
                c_ = re.split(r',\s+', _tidy(f['lead']))
                j_ = re.match(r"^(?P<j>.{8,}?),?\s+(?:we|i|kami)\s+(?:will\s+|would\s+|shall\s+|can\s+|do\s+)?(?:charge|quote|need|offer|bill|impose|caj)\b[\w\s]*$", _tidy(f['lead']), _F)
                if j_ and _is_service(j_.group('j')) and not _amounts(j_.group('j')):
                    w = re.sub(r'^(?:for\s+|untuk\s+)?(?:each|every|any|the|setiap)\s+', '', strip_words(j_.group('j')) or j_.group('j'), flags=_F)      # "For each additional drop point we charge RM 180"
                elif len(c_) > 1 and _WE.match(c_[-1]) and _is_service(c_[-2]) and len(c_[-2]) >= 8 and not _amounts(c_[-2]):
                    w = strip_words(c_[-2])                          # "the container returns empty to …, haulier charge additional RM 280"
            if f.get('par') and (w == f['par'] or f['anon'] and _is_service(f['par'])):
                w = ''
            if f['anon'] and w:
                f['name'], f['anon'] = strip_words(w) or w, False
                f['from_after'] = True
        after_ = f['tail'] or f.get('rest0', '')
        fr_ = re.match(r"^\W*(?:(?P<n>[A-Za-z][A-Za-z ]{3,30}?)\s+)?free\s+(?:for\s+)?(?:the\s+)?(?:first\s+)?(?P<q>\d+\s*(?:days?|hours?|hrs?))\b.{0,20}$", f['name'], _F)
        if fr_ and not (fr_.group('n') and _is_service(fr_.group('n'))):
            w = _after_words(after_)                                 # "Free 5 days then RM 25/day/cont for demurrage"
            if w and _is_service(w):
                f['name'], f['anon'], f['cond'], f['note'] = strip_words(w) or w, False, 'if', 'after ' + fr_.group('q') + ' free'
        side = re.match(r"^[\s,(]*(?:charges?\s+)?(?:at|payable\s+at|on)\s+(?:the\s+)?(origin|destination|loading\s+port|discharge\s+port|port\s+of\s+(?:loading|discharge)|pol|pod)\b", after_, _F)
        if side and (f['anon'] or not SERVICE.search(re.sub(r'\b(?:charges?|pay|have|summary)\b', '', f['name'], flags=_F))):
            z_ = side.group(1)
            f['name'], f['anon'] = (z_.upper() if len(z_) == 3 else z_[:1].upper() + z_[1:].lower()) + ' charges', False       # "you will have to pay RM 1,935 per container at origin"
        if f['anon'] or not _is_service(f['name']):
            w = _IF_NEED.match(after_)
            y = re.search(r"\b(?:wait(?:ing|s)?|standby|stand-by|menunggu|tunggu)\b", f['lead'] + ' ' + after_[:60], _F)
            z = re.search(r"\b(weekends?|saturdays?|sundays?|public\s+holidays?|night(?:\s+shift)?|after\s+office\s+hours?)\b", f['lead'] + ' ' + after_[:60], _F)
            if y and re.match(r'(?:hours?|hrs?|hr|jam|days?|hari)$', f['unit'] or '', _F):
                f['name'], f['anon'], f['cond'] = 'Waiting time', False, 'if'
            elif z and f['pct']:
                f['name'], f['anon'], f['cond'] = z.group(1)[:1].upper() + z.group(1)[1:].lower() + ' surcharge', False, 'if'
            elif w and f['anon']:
                f['name'], f['anon'], f['cond'], f['from_after'] = 'Extra: ' + _tidy(w.group('w')), False, 'if', True
        x_ = _PER.match(after_ if not f['unit'] else s[f.get('at', 0):])
        if x_ and x_.group('x') and not f['pct']:                     # "RM 200 for every extra hour"
            f['name'], f['anon'], f['cond'] = (f['name'] + ' — ' if not f['anon'] and _is_service(f['name']) else '') + ('Extra ' + x_.group('u').lower()), False, 'if'
        own = f['name']
        if f.get('par') and (len(boxes) > 1 and f in boxes or f['anon'] or not _is_service(f['name']) or base and not strip_words(re.sub(r'\([^()]*\)', '', f['lead']))):
            p = f['par']
            bx = re.fullmatch(r"(20|40|45)\s*(?:'|ft|feet|footer)?\s*(gp|dc|dv|hc|hq|fr|ot|rf)?(?:\s*containers?)?", p, _F)
            nm = base if f['anon'] else f['name']
            if bx and nm and _is_service(nm):                         # "trucking RM 750 for 20ft and RM 950 for 40ft; port charges RM 285 for the 20ft …"
                f['name'], f['anon'], f['box'], f['par'] = nm, False, bx.group(1) + (bx.group(2) or 'GP').upper().replace('HQ', 'HC').replace('DC', 'GP').replace('DV', 'GP'), ''
                p = ''
            if p and re.fullmatch(r'\d{1,3}\s*-?\s*(?:t|tons?|tonnes?|tan)', p, _F):
                p += ' lorry'
            if p:
                f['name'] = p + (', ' + (base if f['anon'] else f['name']) if (base if f['anon'] else f['name']) else '')
                f['anon'] = False
                f['size'] = True
        elif not f['anon'] and k and base and _is_service(base) and not _is_service(f['name']) and re.search(r'[A-Za-z]{3}', f['name']) and not f['pct'] and not _a_fee(f['name']):
            w_ = SERVICE.search(base).group(0)                        # "Transport to Example Port A is …, to Example Port B is …"
            f['name'] = re.search(r'[A-Za-z/&-]*' + re.escape(w_) + r'[a-z]*', base).group(0) + ' — ' + f['name']
            f['unit'] = f['unit'] or fees[0]['unit']
        elif f['anon'] and base and k:
            f['name'], f['anon'] = base, True
        if re.fullmatch(_SIZE, f['name'], _F):
            f['size'] = True
        if not base:
            base = own
        if f.get('par') and not f.get('size'):
            f['note'] = f['par']
        box = re.fullmatch(r"(20|40|45)\s*(?:'|ft|feet)?\s*(gp|dc|dv|hc|hq|fr|ot|rf)?(?:\s*container)?", f['unit'] or '', _F)
        if box and not re.search(r"\b(?:20|40|45)\s*'?\s*(?:ft|gp|hc|hq|dc|fr|ot|rf)?\b", f['name'], _F):
            f['box'] = box.group(1) + (box.group(2) or 'GP').upper().replace('HQ', 'HC').replace('DC', 'GP').replace('DV', 'GP')
        if f['anon'] and not f['name'] and re.search(r'trailer|low\s*-?\s*(?:bed|loader)|flat|side\s*-?\s*loader', f['unit'], _F):
            r_ = _ROUTE.search(s) or re.search(r'\bto\s+[A-Z][\w ]{2,40}', f['tail'])
            f['name'], f['anon'] = f['unit'] + (' ' + _tidy(r_.group(0)) if r_ else ''), False
        if f['head'] and (f['anon'] or not _is_service(f['name']) and not _a_fee(f['name'])) and _is_service(f['head']):
            f['name'] = f"{f['head']} — {f['name']}" if f['name'] and f['name'] != f['head'] else f['head']
            f['anon'] = False
        x = re.match(r"^(?P<n>.{4,60}?)\s*(?:—|,|\bfor\b)?\s*(?P<c>\(?(?:the\s+)?(?:(?:if\s+)?(?:more\s+than|longer\s+than|after(?:\s+(?:the\s+)?(?:first|free))?|exceed(?:ing|s)?|beyond|above|over|in\s+excess\s+of|first)\s+\d+\s*(?:hours?|hrs?|days?|jam|hari|km|nights?|free|calendar|working)|\d+\s*(?:hours?|days?|hrs?)\s+free|thereafter|selepas).*)$", f['name'], _F)
        if x and _is_service(x.group('n')):                          # "Waiting time more than 4 hours": the condition is a note
            f['name'] = _tidy(x.group('n'))
            f['note'] = (_tidy(re.sub(r'\s*,?\s*(?:thereafter|then)\s*$', '', x.group('c'), flags=_F)) + ('; ' + f['note'] if f['note'] else ''))[:160]
            f['cond'] = 'if'
        mm = _MIN_N.search(f['tail'] or f.get('rest0', '')) or _MIN_N.search(f['lead'])
        if mm and f['min'] is None and f['unit'] and f['v'] > 0 and not f['pct']:
            f['min'] = round(float(mm.group('q').replace(',', '')) * f['v'], 2)
            f['minof'] = mm.group('u')
            f['name'] = _tidy(re.sub(r'[\s,(]*(?:with\s+|for\s+|subject\s+to\s+)?' + _MIN_N.pattern + r'\)?', '', f['name'], flags=_F)) or f['name']
        f['name'] = _tidy(re.sub(r'\s*\bmin(?:imum)?\.?\s*$', '', f['name'], flags=_F))
        f['incl'] = covers(f['tail']) if f['tail'] else []
        if not f['incl'] and k == 0 and len(fees) == 1:
            f['incl'] = covers(s)
        said = f['name'] + ' ' + f['lead'] + ' ' + (f['tail'] if len(fees) == 1 or not f['tail'] else re.split(r'[,;.]', f['tail'])[0])
        if _TIMED.search(f['name']) or _IF.search(f['name']) or (len(fees) == 1 or k == 0) and _IF.search(said) and re.search(r'\bcharge|\bRM|\bmore\s+than|\bif\b|\bshould\b|\bafter\b|\bexceed', said, _F) and not re.search(r'\bif\s+you\s+(?:agree|accept|confirm|proceed)\b', said, _F):
            f['cond'] = 'if'
            if _A_LORRY.match(f['name']) and not _TIMED.search(said):
                f['cond'], f['alt'] = '', True                        # 1D52: "If use 10 ton is RM 1,050": the other lorry to choose from, no extra
        if re.search(r'\bat\s+(?:actual\s+)?cost\b', f['lead'], _F) and re.search(r'\b(?:est|approx|about|around|roughly|abt)', f['lead'], _F):
            f['cond'] = 'cost'                                        # "Terminal charges - at cost (est. RM 320)"
            f['name'] = _tidy(re.sub(r'[\s,(–-]*\bat\s+(?:actual\s+)?cost\b.*$', '', f['name'], flags=_F)) or f['name']
        if f.get('borne'):
            f['cond'] = 'cost'
        near = f['lead'] + ' ' + re.split(r'(?<=[.;])\s', (f['tail'] or f.get('rest0', '')))[0]
        if LUMP.search(near) or f['unit'] == 'lump sum':
            f['lump'] = True
    if len(fees) > 1 and fees[-1]['incl'] and fees[-1].get('box'):
        for f in fees[:-1]:
            if f.get('box') and not f['incl']:
                f['incl'] = list(fees[-1]['incl'])                   # "USD 3,150 per 40'HC and USD 1,850 per 20'GP, inclusive of BAF"
    return [f for f in out if f.get('role')] + fees


_A_LORRY = re.compile(r'^\W*(?:(?:a|an|the|our)\s+)?(?:lorry|lori|truck|trailer|low\s*-?\s*(?:loader|bed))?\s*(?:\d{1,3}\s*-?\s*(?:t|tons?|tonners?|tonnes?|tan|ft|feet|footer)\b\s*)+(?:lorry|lori|truck|trailer|low\s*-?\s*(?:loader|bed))?\W*$|^\W*low\s*-?\s*(?:loader|bed)\W*$', _F)


def subject_of(lines):
    """What the message is about: "Re: Quotation for transport of steel structure" -> "Transport of steel structure"."""
    for t in lines[:25]:
        m = re.match(r'^\W*(?:(?:re|subject|subj|title|perkara|quotation\s+for|project\s+title)\b\s*[:\-–]?|(?:job|scope(?:\s+of\s+works?)?|works?|service|description|details|kerja)\s*:)\s*(?P<w>.{6,140})$', t, _F)
        if not m or priced(t):
            continue
        w = re.sub(r'^(?:(?:re|fw|fwd)\s*:\s*)+', '', m.group('w'), flags=_F)
        w = re.sub(r"^(?:our\s+|the\s+)?(?:quotation|quote|price|proposal|offer|rates?|rfq|request\s+for\s+quotation|sebut\s*harga)\s*(?:for|of|on|to|:|-|–|untuk|bagi)?\s*(?:the\s+)?", '', w, flags=_F).strip(' .:-–')
        if re.search(r'[a-z]{4}', w, _F) and _is_service(w):
            return w[:1].upper() + w[1:140]
    return ''


def sentence_like(t):
    """A line of text with a price in it that is not simply "Name: RM 1.00 per trip"."""
    s = str(t or '').strip()
    am = _amounts(s, True)
    if not am:
        return False
    if len(am) > 1:
        return True
    a = am[0]
    lead = s[:a['a']].strip()
    if not lead or a['pct'] or re.match(r'^\s*(?:\((?!\s*(?:excl|incl|nett|sst|\d+\s*%))|w\s*/\s*m\b|rt\b|cbm\b)', s[a['b']:], _F) or re.match(rf"^\s*(?:/\s*|per\s+)(?:{UNIT_WORD})\s*(?:/|per\b)", s[a['b']:], _F):
        return True
    return not re.fullmatch(r"\W*(?:\d{1,2}[.)]\s*)?[A-Za-z(][\w /&()'.\-+]{2,60}?\s*[:=]", lead) or bool(re.search(r"\b(?:we|our|is|are|will|be|quote|offer|please|total|lump|prices?|rates?|follows?|quotation|offer|harga|cost)\b", lead, _F))
