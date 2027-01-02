"""1D78 · what the owl says about using the system follows the system as it is now: it sent people to choose the job before the scan, to a button that
is hidden today, and a supplier's quotation into the job instead of Quote Data. Quote Data had no help at all."""
import re
import sys
import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))
import assistant_guide as G            # noqa: E402
import assistant_plus as P             # noqa: E402

ok = bad = 0


def check(name, good, info=''):
    global ok, bad
    if good:
        ok += 1
    else:
        bad += 1
        print('FAIL', name, '<-', str(info)[:300])


def key(q, view=''):
    return (G.howto(P.to_english(q), view) or {}).get('key')


def words(k):
    return ' '.join(next(steps for x, _, _, _, steps in G.HOWTO if x == k))


for q, k in (('how do I scan a quotation', 'quote_scan'), ('how to upload the supplier quotation', 'quote_scan'), ('can I import a quotation from excel', 'quote_scan'), ('how do I scan a supplier price list', 'quote_scan'),
             ('how do I put a quotation into a job', 'job_map'), ('how do I map a supplier quote', 'job_map'), ('how do I add a quotation to my job', 'job_map'),
             ('how do I compare the suppliers', 'quote_compare'), ('how do I find the cheapest supplier', 'quote_compare'),
             ('how do I delete a quotation', 'quote_delete'), ('I deleted a quotation by mistake', 'quote_delete'), ('how to delete a project', 'quote_delete'), ('can i delete a job', 'job_delete'),
             ('how do I change a quotation', 'quote_overwrite'), ('replace a supplier quotation', 'quote_overwrite'),
             ('how do I send a job back', 'job_back'), ('my job was sent back, what do I do', 'job_back'), ('how do I reject a job', 'job_back'), ('what do i do with a returned invoice', 'invoice_returned'),
             ('how do I set the budget', 'job_budget'), ('how do I transfer the budget to another job', 'job_budget'),
             ('how do I scan an invoice', 'invoice_scan'), ('can I scan several invoices at once', 'invoice_scan'), ('how does the invoice check work', 'invoice_scan'),
             ('how do I print an invoice check', 'invoice_print'), ('how do I print the invoices for finance', 'invoice_print'), ('how can I export the invoices to excel', 'export_any'), ('how do I print a job', 'job_print'),
             ('how do I approve an invoice', 'job_approve'), ('how do I create a job', 'job_create'), ('how do I send a job to the manager', 'job_send')):
    check('asked: ' + q, key(q) == k, key(q))
H = '\u600e\u4e48'
for q, k in ((H + '\u626b\u53d1\u7968', 'invoice_scan'), (H + '\u626b\u63cf\u62a5\u4ef7\u5355', 'quote_scan'), (H + '\u9000\u56dejob', 'job_back'), (H + '\u6279\u51c6\u53d1\u7968', 'job_approve'),
             ('\u9884\u7b97' + H + '\u8bbe', 'job_budget'), (H + '\u505awork order', 'job_work_order'), (H + '\u5f00job', 'job_create'), (H + '\u6bd4\u8f83\u4f9b\u5e94\u5546', 'quote_compare'), (H + '\u6539\u62a5\u4ef7', 'quote_overwrite'),
             ('macam mana nak scan invois', 'invoice_scan')):
    check('asked in Chinese or Malay, meant as ' + k, key(q) == k, (P.to_english(q), key(q)))
check('"not approved yet" still asks for the list, not for the way', 'not approved' in P.to_english('\u8fd8\u6ca1\u6279\u51c6') and 'how to' not in P.to_english('\u54ea\u4e9b\u8fd8\u6ca1\u6279\u51c6'))

scan = words('invoice_scan')
check('the invoice comes first, its job is found on it', 'one or several' in scan and 'The job is found by the project number' in scan and 'Choose the job it belongs to' not in scan, scan)
check('the buttons of the check as they are now', all('**%s**' % b in scan for b in ('+ Scan new invoice', 'Continue \u2192', 'Explain the next fee', 'Send to the Manager')) and 'Confirm Invoice Details' not in scan and 'Scan invoice PDF' not in scan)
check('a job takes the quotations of its project number', 'come in by themselves' in words('job_create') and 'project number' in words('job_create'))
check('a quotation goes into Quote Data', words('quote_scan').startswith('Open **Quote Data**'))
check('no words of an old page', not any(w in ' '.join(words(x[0]) for x in G.HOWTO) for w in ('**Lorry Quotes**', '**Renew**', 'The bell at the top')))

buddy = (ROOT / 'web' / 'bm_buddy.js').read_text(encoding='utf-8')
check('Quote Data has its name and its help', "lorry:'Quote Data'" in buddy and re.search(r"\n lorry:\['\*\*Scan quotations\*\*", buddy) and re.search(r"\n lorry:\['How do I scan a quotation\?'", buddy))
check('… and says what stands on the screen', "if(v==='lorry')return quoteLabel(title);" in buddy and "else if(v==='lorry'){label=quoteLabel(title)" in buddy)
check('AI Verification: the invoice and its job are found, the word behind a fee is said', 'the invoice is found by itself, and its job by the project number on it' in buddy and 'choose its job (J-number)' not in buddy and '**Needs its D/O** for a lorry trip' in buddy)
for q in re.findall(r"\n lorry:\[('How do I.*?)\],", buddy):
    for one in re.findall(r"'([^']+)'", q):
        check('the question offered on Quote Data has an answer: ' + one, one.startswith('Which') or key(one, 'lorry') is not None, one)
# ── with the AI on: it gets the guide of the app for a question that asks how, and nothing more for the others ──
import ai_agent                        # noqa: E402
g = ai_agent.app_guide('how do I scan several invoices at once?', {'view': 'verification'})
check('the AI gets the steps with the buttons of the app', 'HOW IT IS DONE IN THIS APP' in g and '**Continue \u2192**' in g and len(g) < 1600, g)
check('… also for a question in Chinese', '**Scan quotations**' in ai_agent.app_guide(H + '\u626b\u63cf\u62a5\u4ef7\u5355'), ai_agent.app_guide(H + '\u626b\u63cf\u62a5\u4ef7\u5355'))
check('… nothing for a question about figures', not ai_agent.app_guide('total cost of PB0981') and not ai_agent.app_guide('which invoices are still open') and not ai_agent.app_guide(''))
print(f'1D78: {ok} passed, {bad} failed')
sys.exit(1 if bad else 0)
