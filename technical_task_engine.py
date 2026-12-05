"""Route requested operations independently; battery-specific slots only for batteries."""
from multi_intent_engine import norm
import re

def tasks(query):
    q=norm(query)
    battery=bool(re.search(r'akumuliator|baterij|\bbattery\b',q))
    # Ignore completed repairs (pakeiciau, replaced) rather than treating them as requests.
    replacement=bool(re.search(r'\b(?:pa)?keis(?:ti|k|kite|t|imas)\b|\b(?:pa)?keitim\w*|\b(?:replace|replacement|change)\b',q))
    registration=bool(re.search(r'\b(?:uz)?registr\w*|\badapt\w*|\bregister\b',q))
    result=[]
    if replacement: result.append(('replacement' if battery else 'component_replacement',query))
    if registration: result.append(('registration' if battery else 'component_registration',query))
    if result: return result
    for key,pattern in [('hv_safety',r'(?:aukstos itampos|\bhv\b).*(?:atjung|izoliu|deaktyv)|(?:atjung|izoliu|deaktyv).*(?:aukstos itampos|\bhv\b)'),('specifications',r'\btalp\w*|\bspecifikacij\w*|\bkiek amper|\bcapacity\b'),('location',r'\bkur\b|\bwhere\b'),('diagnostics',r'\bpatikrin\w*|\bdiagnostik\w*|\btest\w*')]:
        if re.search(pattern,q): return [(key,query)]
    return [('general',query)]
