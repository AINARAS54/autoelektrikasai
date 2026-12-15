"""Diagnostic evidence extraction and session comparison; no vehicle-specific rules."""
import re
from html import escape

CODE = re.compile(r'^([0-9A-F]{6}|[PBCU][0-9A-F]{4}):\s*(.+)$', re.I)
COUNT = re.compile(r'^\d+\s+Fault Codes?$', re.I)

def parse_report(text):
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    lines = [x for i,x in enumerate(lines) if i == 0 or x != lines[i-1]]
    rows = []
    module = ''
    for i,line in enumerate(lines):
        if COUNT.fullmatch(line) and i:
            module = lines[i-1]
        m = CODE.fullmatch(line)
        if m:
            rows.append({'code':m[1].upper(),'description':m[2],'module':module,'status':None})
    return normalize(rows)

def normalize(rows):
    out = {}
    for row in rows:
        if isinstance(row,str): row = {'code':row}
        if not isinstance(row,dict): continue
        code = str(row.get('code') or '').strip().upper()
        if not re.fullmatch(r'[0-9A-F]{6}|[PBCU][0-9A-F]{4}',code): continue
        item = {k: str(row[k]).strip() if row.get(k) is not None else None for k in ('module','description','status')}
        item['code'] = code
        key = (code,(item['module'] or '').casefold())
        old = out.setdefault(key,item)
        for k,v in item.items():
            if v: old[k] = v
    return list(out.values())

def records(vision):
    obd = vision.get('obd') or {}
    rows = normalize(obd.get('details') or [])
    known = {r['code'] for r in rows}
    return normalize(rows + [c for c in obd.get('codes') or [] if isinstance(c,str) and c.upper() not in known])

def is_diagnostic(vision):
    return bool(vision.get('ok') and (records(vision) or vision.get('document_type') in ('diagnostic_report','service_report','obd_scanner')))

def format_report(vision):
    rows = records(vision)
    lines = ['🔧 <b>Diagnostikos duomenys</b>',f'Klaidų įrašai: {len(rows)}']
    module = None
    for r in rows:
        if r['module'] != module:
            module = r['module']
            lines.append('\n<b>'+escape(module or 'Modulis nenurodytas')+'</b>')
        lines.append(escape(r['code'] + ' – ' + (r['description'] or 'Aprašymas nenurodytas') + (' ['+r['status']+']' if r['status'] else '')))
    if not rows: lines.append('Klaidų kodų nenuskaityta.')
    if any(not r['status'] for r in rows): lines.append('\nDaliai įrašų aktyvumo būsena nenurodyta.')
    return '\n'.join(lines)

def session_evidence(ctx, vision):
    vin = (vision.get('vehicle') or {}).get('vin')
    oldvin = (ctx.get('vehicle') or {}).get('vin')
    if vin and oldvin and vin.upper()!=oldvin.upper(): return []
    return [v for v in ctx.get('uploaded_diagnostics',[]) if isinstance(v,dict) and is_diagnostic(v)][-10:]
