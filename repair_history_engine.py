import datetime
import re
from context_engine import load_context, save_context
from multi_intent_engine import norm

def add_repairs(base, chat, statements):
    ctx = load_context(base, chat)
    records = ctx.setdefault('repairs', [])
    for statement in statements:
        n = norm(statement)
        part = '12 V akumuliatorius' if re.search(r'12\s*v', n) and 'akumuliator' in n else None
        record = {'text': statement, 'part': part, 'action': 'replacement' if re.search(r'pakeic|pakeist|replaced', n) else 'repair', 'time': datetime.datetime.now(datetime.UTC).isoformat(), 'outcome': 'unknown'}
        if not records or records[-1].get('text') != statement:
            records.append(record)
    return save_context(base, chat, ctx)
