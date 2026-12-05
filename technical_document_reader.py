"""Bounded public technical document reader. No authentication or redirects."""
import logging,re
from html.parser import HTMLParser
from urllib.parse import urlsplit,urljoin
import requests
from source_trust_engine import classify
log=logging.getLogger(__name__)
class Reader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.parts=[]; self.links=[]; self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style','nav','footer','header','noscript'): self.skip+=1
        if tag=='a' and not self.skip:
            href=dict(attrs).get('href'); self.links.append(href) if href else None
    def handle_endtag(self,tag):
        if tag in ('script','style','nav','footer','header','noscript'): self.skip=max(0,self.skip-1)
    def handle_data(self,data):
        if not self.skip and data.strip(): self.parts.append(data.strip())
def allowed(url):
    try:
        p=urlsplit(url)
        return p.scheme=='https' and not p.username and not p.password and p.port in (None,443) and classify(url)[0]=='high'
    except ValueError: return False
def fetch(url):
    if not allowed(url): return '',[]
    try:
        with requests.get(url,timeout=(3,6),stream=True,allow_redirects=False,headers={'User-Agent':'AutoElektrikasAI/44'}) as r:
            if r.status_code!=200: return '',[]
            data=bytearray()
            for chunk in r.iter_content(16384):
                data.extend(chunk)
                if len(data)>1500000: return '',[]
            ct=r.headers.get('Content-Type','').lower()
            if 'pdf' in ct:
                import fitz
                with fitz.open(stream=bytes(data),filetype='pdf') as doc: return '\n'.join(p.get_text() for p in list(doc)[:12])[:24000],[]
            if 'html' not in ct: return '',[]
            parser=Reader(); parser.feed(bytes(data).decode('utf-8' if not r.encoding or r.encoding.lower()=='iso-8859-1' else r.encoding,errors='replace'))
            return '\n'.join(parser.parts)[:24000],[urljoin(url,x) for x in parser.links]
    except Exception as exc: log.info('[V45] Document unavailable: %s',type(exc).__name__); return '',[]
def enrich(sources,limit=5):
    out=[dict(s) for s in sources]; seen={s['url'] for s in out}; queue=list(out); count=0; discovered=0
    while queue:
        s=queue.pop(0)
        if count>=limit and not (s.get('document_text') and 'related_links' in s): continue
        if not allowed(s['url']): continue
        if s.get('document_text') and 'related_links' in s:
            body,links=s['document_text'],s['related_links']
        else:
            count+=1; body,links=fetch(s['url'])
        if len(body)<200: continue
        s['document_text']=body; s['related_links']=links; log.info('[V45] Document read chars=%s',len(body))
        for url in sorted(links,key=lambda u: not bool(re.search(r'battery%20change|high.voltage|safety|disconnect|remove%20and%20install',u,re.I))):
            if discovered>=8: break
            if url in seen or not allowed(url) or not re.search(r'battery|voltage|safety|disconnect|register|batterie|spannung|remove|install|replace|repair|torque|special%20tool|preliminary|tightening|ausbau|einbau|sicherheit',url,re.I): continue
            if urlsplit(url).hostname!=urlsplit(s['url']).hostname: continue
            seen.add(url); tier,name=classify(url); item=dict(url=url,tier=tier,name=name,title='',evidence=''); queue.insert(0,item); out.append(item); discovered+=1
    return [s for s in out if s.get('document_text') or s.get('evidence')]
