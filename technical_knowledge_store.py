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
        if item and time.time()-item.get('saved_at',0)<30*86400 and item.get('reviewed') and item.get('ok') and not item.get('partial') and item.get('validation_version')=='53': return item
    except Exception: log.warning('[V39] Knowledge read failed')
def save(query,vehicle,result):
    if result.get('partial') or not result.get('reviewed') or not result.get('ok') or result.get('validation_version')!='53': return
    try:
        persistent_store.write(path_for(query,vehicle),dict(result,saved_at=time.time()))
        log.info('[V42] Knowledge saved')
    except Exception: log.warning('[V39] Knowledge write failed')


def evidence_path(vehicle):
    identity={k:str(vehicle[k]) for k in ('brand','model','year','engine','variant','fuel','platform') if vehicle.get(k)}
    return path_for('V45 evidence candidates',identity)

def load_evidence(vehicle):
    if not all(vehicle.get(k) for k in ('brand','model','year')): return []
    try:
        item=persistent_store.read(evidence_path(vehicle)) or {}
        if item.get('kind')=='evidence_candidates' and time.time()-item.get('saved_at',0)<30*86400:
            return item.get('sources',[])
    except Exception: log.warning('[V43] Evidence read failed')
    return []

def save_evidence(vehicle,sources):
    if not all(vehicle.get(k) for k in ('brand','model','year')): return
    try:
        merged={s['url']:s for s in load_evidence(vehicle)}
        for s in sources:
            if s.get('tier')=='high' and (s.get('document_text') or s.get('evidence')):
                merged[s['url']]={k:s[k] for k in ('url','name','title','tier','evidence','document_text','related_links') if k in s}
        persistent_store.write(evidence_path(vehicle),dict(kind='evidence_candidates',sources=list(merged.values())[-20:],saved_at=time.time()))
        log.info('[V43] Evidence candidates saved; not a validated procedure')
    except Exception: log.warning('[V43] Evidence write failed')
