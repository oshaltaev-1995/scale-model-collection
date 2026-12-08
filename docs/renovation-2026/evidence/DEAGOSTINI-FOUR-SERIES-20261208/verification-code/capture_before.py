"""Unauthenticated public GET only. Signed URLs never persisted or printed."""
import json,urllib.request,urllib.parse,time,math,hashlib
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,timezone
from pathlib import Path
W=Path(__file__).resolve().parent
BASE='https://omaverstas.com/api/v1/catalogue/items'
def now(): return datetime.now(timezone.utc).isoformat()
def safe_error(e): return {'error_type':type(e).__name__,'status':getattr(e,'code',None)}
def get(url,locale='ru',binary=False):
 for attempt in range(3):
  try:
   req=urllib.request.Request(url,headers={'X-OMA-Locale':locale,'User-Agent':'OMA-DeAgostini-readonly-preflight/1'})
   with urllib.request.urlopen(req,timeout=45) as r: body=r.read()
   return body if binary else json.loads(body)
  except Exception as e:
   if attempt==2: raise
   time.sleep(0.5*(attempt+1))
def sanitize(v):
 if isinstance(v,dict): return {k:sanitize(x) for k,x in v.items()}
 if isinstance(v,list): return [sanitize(x) for x in v]
 if isinstance(v,str) and v.startswith(('https://','http://')):
  u=urllib.parse.urlsplit(v)
  return urllib.parse.urlunsplit((u.scheme,u.netloc,u.path,'',''))
 return v
def page(locale,n):
 d=get(BASE+'?page_size=100&page='+str(n),locale)
 return {'locale':locale,'page':n,'checked_at':now(),'total':d['total'],'items':sanitize(d['items'])}
start=now(); first={l:page(l,1) for l in ('ru','en')}; pages={l:[first[l]] for l in first}
print(json.dumps({'phase':'before_begin','total':{l:first[l]['total'] for l in first}}),flush=True)
with ThreadPoolExecutor(max_workers=8) as pool:
 futures={pool.submit(page,l,n):(l,n) for l in first for n in range(2,math.ceil(first[l]['total']/100)+1)}
 for f in as_completed(futures):
  l,n=futures[f]
  try: pages[l].append(f.result())
  except Exception as e: pages[l].append({'locale':l,'page':n,**safe_error(e)})
  if sum(map(len,pages.values()))%20==0: print(json.dumps({'phase':'before_pages','completed':sum(map(len,pages.values()))}),flush=True)
items={l:sorted([i for p in pages[l] for i in p.get('items',[])],key=lambda i:i['id']) for l in pages}
by={l:{i['id']:i for i in items[l]} for l in items}
issues={l:{'expected_total':first[l]['total'],'actual_items':len(items[l]),'unique_ids':len(by[l]),'errors':[p for p in pages[l] if p.get('error_type')],'totals':sorted(set(p.get('total') for p in pages[l] if p.get('total') is not None))} for l in pages}
report={'schema_version':1,'started_at':start,'completed_at':now(),'mode':'GET-only BEFORE any publication; API locale header ru/en; no signed URLs saved','counts':issues,'same_uuid_set_ru_en':set(by['ru'])==set(by['en']),'same_primary_media_ru_en':all((i.get('primary_image') or {}).get('media_id')==(by['en'].get(u,{}).get('primary_image') or {}).get('media_id') for u,i in by['ru'].items()),'ru':items['ru'],'en':items['en']}
(W/'before-global4046.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
(W/'before-global4046.sha256').write_text(hashlib.sha256((W/'before-global4046.json').read_bytes()).hexdigest()+'  before-global4046.json\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('ru','en')},ensure_ascii=False),flush=True)
