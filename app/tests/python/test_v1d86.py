"""1D86: the delivery date of a job stands on its work order as every other date there; what the helper says about the worksheet is where it is now.
Synthetic data only, no database."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
import workorders as WO                                # noqa: E402

ok = bad = 0


def check(name, good, info=''):
    global ok, bad
    if good:
        ok += 1
    else:
        bad += 1
        print('FAIL', name, '<-', str(info)[:400])


D = WO._day_said
check('a day as the other dates of a work order', D('2027-01-10') == '10-Jan-2027' and D('2026-12-28T00:00:00') == '28-Dec-2026', (D('2027-01-10'), D('2026-12-28T00:00:00')))
check('words stay as they are, and a day that is none', D('2 weeks') == '2 weeks' and D('') == '' and D(None) == '' and D('2027-02-31') == '2027-02-31' and D('10 Jan') == '10 Jan')
web = ROOT / 'web'
js = (web / 'deliveries.js').read_text(encoding='utf-8')
check('… and the delivery that is planned from it still knows the day', "'janfebmaraprmayjunjulaugsepoctnovdec'" in js)
guide = (ROOT / 'backend' / 'assistant_guide.py').read_text(encoding='utf-8')
check('the helper says where the folded tools are', all(t in guide for t in ('More tools → Last Price', 'More tools → ✉ Ask suppliers for rates', 'More tools → Arrange fees')))
page = (web / 'quotation_workbench.html').read_text(encoding='utf-8')
check('… under the name of the button', re.search(r'id="worksheetTools"[^>]*>More tools', page) is not None)
print(f'1D86: {ok} passed, {bad} failed')
sys.exit(1 if bad else 0)
