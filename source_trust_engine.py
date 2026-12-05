import json
from pathlib import Path
from urllib.parse import urlsplit
CONFIG=json.loads((Path(__file__).parent/'data/trusted_technical_sources.json').read_text(encoding='utf-8'))
def classify(url):
    try: host=(urlsplit(url).hostname or '').lower()
    except ValueError: return 'unknown','Šaltinis'
    for tier, entries in CONFIG.items():
        for domain,name in entries.items():
            if host==domain or host.endswith('.'+domain): return tier,name
    return 'unknown',host
