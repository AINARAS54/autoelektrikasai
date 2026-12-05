import logging,os
try:
    from openai import OpenAI
except ImportError:
    OpenAI=None
from technical_research_engine import research
logger=logging.getLogger(__name__)
def web_search_answer(query,vehicle=None):
    key=os.getenv('OPENAI_API_KEY','').strip()
    model=os.getenv('OPENAI_SEARCH_MODEL',os.getenv('OPENAI_MODEL','gpt-4.1-mini'))
    if not key or OpenAI is None: return {'ok':False,'error':'Search unavailable'}
    try: return research(OpenAI(api_key=key,timeout=45,max_retries=0),model,query,vehicle or {})
    except Exception as exc:
        logger.warning('[V39] Search failed: %s',type(exc).__name__)
        return {'ok':False,'error':type(exc).__name__}
