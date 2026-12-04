"""Optional Supabase JSON storage; local files remain a migration source."""
import os, json
from pathlib import Path
import requests

def remote(method, **kwargs):
    url=os.getenv('SUPABASE_URL','').rstrip('/')
    key=os.getenv('SUPABASE_SERVICE_ROLE_KEY','')
    if not url and not key: return None
    if not url or not key: raise RuntimeError('Incomplete Supabase configuration')
    r=requests.request(method,url+'/rest/v1/ae_diagnostics',headers={'apikey':key,'Authorization':'Bearer '+key,'Prefer':'resolution=merge-duplicates,return=minimal'},timeout=15,**kwargs)
    r.raise_for_status()
    return r.json() if r.content else []

def read(path):
    path=Path(path); kind=path.parent.name
    rows=remote('GET',params={'kind':'eq.'+kind,'record_id':'eq.'+path.stem,'select':'payload'})
    if rows: return rows[0]['payload']
    if path.exists():
        data=json.loads(path.read_text(encoding='utf-8'))
        if rows is not None: write(path,data)
        return data
    return None

def write(path,data):
    path=Path(path)
    remote('POST',json={'kind':path.parent.name,'record_id':path.stem,'payload':data})
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8'); tmp.replace(path)

def delete(path):
    path=Path(path); remote('DELETE',params={'kind':'eq.'+path.parent.name,'record_id':'eq.'+path.stem}); path.unlink(missing_ok=True)

def archives(directory,chat):
    directory=Path(directory)
    rows=remote('GET',params={'kind':'eq.cases_archive','record_id':'like.*-'+chat,'select':'record_id,payload'})
    found={r['record_id']:r['payload'] for r in (rows or [])}
    for p in directory.glob('*-'+chat+'.json'):
        if p.stem not in found: found[p.stem]=read(p)
    return found
