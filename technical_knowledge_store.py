import hashlib,json,logging,time
from pathlib import Path
import persistent_store
log=logging.getLogger(__name__)
def path_for(query,vehicle):
    key=json.dumps([query.strip().casefold(),vehicle],sort_keys=True,ensure_ascii=False)
    return Path(__file__).parent/'runtime'/'technical_knowledge'/ (hashlib.sha256(key.encode()).hexdigest()+'.json')
def lookup(query,vehicle):
    try:
        item=persistent_store.read(path_for(query,vehicle))
        if item and time.time()-item.get('saved_at',0)<30*86400 and item.get('reviewed') and item.get('ok') and not item.get('partial') and item.get('validation_version')=='39.3': return item
    except Exception: log.warning('[V39] Knowledge read failed')
def save(query,vehicle,result):
    if result.get('partial') or not result.get('reviewed') or not result.get('ok') or result.get('validation_version')!='39.3': return
    try:
        persistent_store.write(path_for(query,vehicle),dict(result,saved_at=time.time()))
        log.info('[V39.3] Knowledge saved')
    except Exception: log.warning('[V39] Knowledge write failed')
