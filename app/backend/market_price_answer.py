"""Strict public market-price answer extraction. Never invent a price.

Only supplied public source text may support a displayed price. This is an
extractive fallback, not a live price feed or substitute for quotation review.
"""
import re
from datetime import datetime, timezone

PRICE_INTENT = re.compile(r'(?i)\b(market\s+(?:price|rate|cost)|price|pricing|how much|cost per|rate per|quotation|spot rate|current rate)\b|市场价|市场价格|报价|运价|多少钱|价格|收费|单价')
CURRENCY = r'(?:RM|MYR|USD|US\$|SGD|EUR|GBP|\$)'
AMOUNT = r'\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?'
PATT = re.compile(rf'(?<![\w])(?P<currency>{CURRENCY})\s*(?P<number>(?:{AMOUNT}))(?!\w)', re.I)
PATT_SUFFIX = re.compile(rf'(?<![\w])(?P<number>(?:{AMOUNT}))\s*(?P<currency>MYR|USD|SGD|EUR|GBP)(?!\w)', re.I)
DATE_RE = re.compile(r'\b(?:20\d{2}[/-]\d{1,2}(?:[/-]\d{1,2})?|\d{1,2}[/-]\d{1,2}[/-]20\d{2}|20\d{2})\b')
UNIT_RE = re.compile(r'(?i)(?:per\s+(?:tonne|ton|kg|mt|container|40\s?[\u2019\']?\s?(?:HC|FCL)?|20\s?[\u2019\']?|unit|trip|day|month|hour|shipment|pallet|m3|cbm|TEU|FEU)|/(?:kg|mt|tonne|ton|unit|trip|day|month|container|TEU|FEU|40HC|20GP|m3|cbm)|每(?:吨|公斤|个|柜|车|趟|月|天))')
STOPWORDS = {'price','market','malaysia','malaysian','latest','today','rate','cost','how','much','what','is','the','of','for','in','and','a','an','my','me','current','search','find','please','shipping','prices','quote','quotation'}

def is_price_question(question):
    return bool(PRICE_INTENT.search(question or ''))

def _terms(question):
    s=question.lower()
    return {w for w in re.findall(r'[a-z][a-z0-9-]{2,}',s) if w not in STOPWORDS}

def _norm_currency(token):
    return {'$':'$ (currency unclear)','US$':'USD','MYR':'RM'}.get(token.upper(),token.upper())

def price_candidates(question, docs, max_results=6):
    """Extract scoped currency amounts with context, not generic numbers.
    Printed amounts alone cannot establish a current market price.
    """
    terms=_terms(question)
    results=[]
    for d in docs or []:
        body=str(d.get('text') or '')
        title=str(d.get('title') or '')
        published=str(d.get('published') or '')
        # Important: reject when a specific product is asked and no product token matches.
        content=(body+' '+title).lower()
        overlap=len([t for t in terms if t in content])
        if terms and not overlap:
            continue
        for match in list(PATT.finditer(body))+list(PATT_SUFFIX.finditer(body)):
            start,end=match.span()
            context=body[max(0,start-100):min(len(body),end+125)].strip()
            # Rates/prices must be described as prices in their immediate context.
            # Avoid treating article revenue, country GDP, etc as a unit quote.
            price_words=re.search(r'(?i)\b(price|pricing|rate|rates|cost|costs|quote|quotation|selling|retail|wholesale|spot|freight|per|/kg|/ton|/mt|/unit)\b|价格|运价|收费|单价|每吨',context)
            unit=UNIT_RE.search(context)
            if not price_words and not unit:
                continue
            # Exclude macro revenue and total trade stats.
            if re.search(r'(?i)\b(?:revenue|exports? worth|market cap|GDP|billion|million worth|trade value)\b',context) and not unit:
                continue
            currency=_norm_currency(match.group('currency'))
            value=match.group('number')
            source_date=published or (DATE_RE.search(context).group(0) if DATE_RE.search(context) else '')
            results.append({'source':d.get('id'), 'title':title,'currency':currency,'amount':value,
                            'unit':unit.group(0) if unit else 'not stated',
                            'date':source_date or 'not stated', 'context':' '.join(context.split()),
                            'strength':overlap+(2 if unit else 0)+(1 if published else 0)})
    results.sort(key=lambda p:p['strength'],reverse=True)
    distinct=[];seen=set()
    for row in results:
        key=(row['source'],row['currency'],row['amount'],row['unit'])
        if key in seen:continue
        seen.add(key);distinct.append(row)
        if len(distinct)>=max_results:break
    return distinct

def price_fallback(question, docs):
    chinese=bool(re.search(r'[\u3400-\u9fff]',question or ''))
    found=price_candidates(question,docs)
    if not found:
        return ('## 价格结论\n**暂时找不到与你查询项目相符、可核实的市场价格。** 我不会用其他地区、产品或运输路线的报价代替。\n\n'
                '## 目前缺少什么\n现有搜索结果没有足够明确的金额、币种和报价单位，或无法确认是你所问项目的价格。\n\n'
                '## 下一步\n请确认产品规格、马来西亚地区、数量与报价单位；优先查找官方价格表或供应商最新报价。相关链接保留在 Sources & Evidence 供核对。'
                if chinese else
                '## Price result\n**No reliable, relevant market price could be established from the retrieved pages.** I will not substitute a price from another product, region or freight lane.\n\n'
                '## Missing evidence\nThe retrieved excerpts do not provide a clear matching amount, currency and unit, or do not establish that the figure applies to your requested item.\n\n'
                '## Next step\nSpecify the product specification, Malaysian location, quantity and pricing unit. Check a dated official price table or request a current supplier quote. The links below remain available for verification.')
    lines=['## 价格重点' if chinese else '## Price findings']
    lines.append('以下是网页摘录中**出现的金额候选值**，不是已经确认的当前成交价；购买前要核对原文、日期和规格。' if chinese else
                 'These are **price candidates mentioned in retrieved page excerpts**, not verified live transaction rates. Confirm the original page, date and specifications before relying on them.')
    for r in found:
        lines.append(f"**[{r['source']}] {r['currency']} {r['amount']} | {r['unit']} | {r['date']}**\n{r['context'][:230]}" )
    lines.append(('## 判断与下一步\n**不能直接把不同单位、产品规格或年份的金额平均成马来西亚市场价。** 若日期未注明或网页不是原始报价，应联系供应商确认最新报价；附上单位、地区和有效日期。' if chinese else
                  '## Decision and next step\n**Do not average figures across different units, specifications or dates.** Undated pages and non-primary prices are not reliable live market quotes. Confirm a recent Malaysian supplier offer with its unit and validity date.'))
    return '\n\n'.join(lines)
