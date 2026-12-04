import datetime, re
import persistent_store as store
from context_engine import load_context, save_context, archive_context, _safe_chat_id, _archive_dir
from vehicle_engine import vehicle_label

def records(base,chat):
    return sorted(store.archives(_archive_dir(base),_safe_chat_id(chat)).items(),key=lambda x:x[1].get('completed_at') or x[1].get('archived_at') or '',reverse=True)

def history_menu(base,chat,menu):
    rows=[]
    for key,ctx in records(base,chat)[:10]:
        rows.append([{'text':vehicle_label(ctx.get('vehicle') or {})+' | '+str(ctx.get('completed_at') or ctx.get('archived_at') or '')[:10],'callback_data':'open:'+key}])
    return {'inline_keyboard':rows+menu['inline_keyboard']}

def restore(base,chat,key):
    data=dict(records(base,chat)).get(key)
    if not data: return None
    current=load_context(base,chat)
    if current.get('last_completed_case_id') != key: archive_context(base,chat)
    data['last_completed_case_id']=key if data.get('status')=='completed' else None
    return save_context(base,chat,data)

def repair_message(text):
    return bool(re.search(r'pakei[čc]iau|pakeistas|pakeičiau|sumontavau|įdėjau|idejau',text.lower()))

def add_repair(base,chat,text):
    ctx=load_context(base,chat)
    ctx.setdefault('repairs',[]).append({'text':text,'time':datetime.datetime.now(datetime.UTC).isoformat()})
    return save_context(base,chat,ctx)
