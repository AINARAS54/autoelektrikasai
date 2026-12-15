"""Session-bound attachment queue. No extraction before explicit confirmation."""
from uuid import uuid4

def enqueue(batch, message):
    batch = dict(batch or {})
    items = list(batch.get('items') or [])
    doc = message.get('document') or {}
    photo = (message.get('photo') or [{}])[-1]
    media = doc or photo
    mime = doc.get('mime_type','')
    if not media.get('file_id') or (doc and not (mime.startswith('image/') or mime == 'application/pdf' or doc.get('file_name','').lower().endswith('.pdf'))):
        raise ValueError('Palaikomi PDF dokumentai ir nuotraukos.')
    key = str(message.get('message_id') or media['file_id'])
    if not any(x['key']==key for x in items):
        if len(items)>=20: raise ValueError('Vienu metu galima analizuoti iki 20 priedų.')
        items.append({'key':key,'message':{k:message[k] for k in ('photo','document','caption','message_id') if k in message},'pdf':bool(doc and (mime=='application/pdf' or doc.get('file_name','').lower().endswith('.pdf')))})
    return {'id':batch.get('id') or uuid4().hex,'items':items,'notice':batch.get('notice')}

def notice(batch):
    n=sum(x['pdf'] for x in batch['items'])
    return f'📎 Gauti priedai\n📄 PDF dokumentai: {n}\n📷 Nuotraukos: {len(batch["items"])-n}\n\nGalite įkelti daugiau priedų.'

def keyboard(batch):
    return {'inline_keyboard':[[{'text':'🔍 Pradėti analizę','callback_data':'batch:start:'+batch['id']}],[{'text':'Atšaukti priedus','callback_data':'batch:cancel:'+batch['id']}]]}
