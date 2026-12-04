import re
import datetime
from multi_intent_engine import norm
from context_engine import save_context

def record_outcome(base, chat, text, ctx):
    if not ctx.get('repairs'): return None
    n = norm(text)
    if re.search(r'\bgedimas (liko|neisnyko|nepasalintas)\b|\bvis dar neveikia\b|\bnepadejo\b', n): outcome = 'unresolved'
    elif re.search(r'\bgedimas (isnyko|pasalintas)\b|\bdabar veikia\b', n): outcome = 'resolved'
    else: return None
    ctx['repairs'][-1]['outcome'] = outcome
    ctx['repairs'][-1]['outcome_text'] = text
    ctx['repairs'][-1]['outcome_time'] = datetime.datetime.now(datetime.UTC).isoformat()
    ctx['repair_outcome'] = outcome
    save_context(base, chat, ctx)
    return outcome
