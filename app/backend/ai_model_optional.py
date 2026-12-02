"""Optional external LLM narration; disabled unless explicitly opted in with env vars.
Only a tightly limited local analysis summary is transmitted. No invoice PDFs, full ledger,
contact addresses, raw submission data, source documents or PDF text are included.
"""
import os


def enabled():
    return os.environ.get('BOILERMECH_ENABLE_CLOUD_AI', '').strip() == '1' and bool(os.environ.get('OPENAI_API_KEY', '').strip())


def enrich(question, local):
    if not enabled():
        return local
    try:
        import requests
        data={
            'question': str(question)[:500],
            'intent': local.get('intent'),
            'record_count': local.get('recordCount'),
            'actual': {'amount': local.get('actual',{}).get('amountDisplay'), 'lines':local.get('actual',{}).get('lines')},
            'quotation': {'lines':local.get('quotation',{}).get('lines')},
            'verified_decision': local.get('decision'),
            'summary': str(local.get('answer',''))[:1000],
            'limitations': list(local.get('warnings') or [])[:4],
        }
        # Don't leak supplier identities or customer projects in the model call: rate
        # comparisons are masked and the numbers are kept locally deterministic.
        dec=data.get('verified_decision') or {}
        if dec:
            safe=dict(dec)
            safe.pop('comparisons',None)
            safe.pop('why',None)
            # Recommendation strings may include supplier and project names: only send
            # confidence and generic next steps. Numerical evidence stays in local UI.
            safe.pop('recommendation',None)
            data['verified_decision']=safe
        data['question']='Please explain the supplied logistics cost findings and decisions in natural business Chinese or English, based only on the aggregate evidence.'
        system=('You are a pragmatic logistics cost adviser. Write at most 90 words in clear business language. '
                'Use only supplied facts. Do not identify a winning supplier without a matched unit-rate analysis. '
                'Never combine ACTUAL with QUOTED or competing quotes. Total monthly changes are not unit-price changes. '
                'Do not invent prices, documents, margins, delivery dates, rankings or savings. '
                'Structure as concise observation and a next step. Do not repeat the deterministic recommendation verbatim.')
        response=requests.post('https://api.openai.com/v1/chat/completions',
           headers={'Authorization':'Bearer '+os.environ['OPENAI_API_KEY'],'Content-Type':'application/json'},
           json={'model':os.environ.get('BOILERMECH_CLOUD_AI_MODEL','gpt-4.1-mini'),
                 'messages':[{'role':'system','content':system},{'role':'user','content':__import__('json').dumps(data,ensure_ascii=False)}],
                 'temperature':0.2,'max_tokens':230}, timeout=14)
        response.raise_for_status()
        content=response.json()['choices'][0]['message']['content']
        if isinstance(content,str) and content.strip():
            local['answer']=content.strip()[:1300]
            local['modelNarrated']=True
    except Exception:
        # Failure does not break grounded local decision support; don't expose secrets.
        local['modelNarrated']=False
    return local
