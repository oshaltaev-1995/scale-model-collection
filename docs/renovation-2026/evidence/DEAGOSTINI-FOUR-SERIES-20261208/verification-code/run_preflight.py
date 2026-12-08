"""Four-series public GET-only preflight; grant querystrings remain only in memory."""
import hashlib,json,math,time,io,urllib.request,urllib.parse
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter
from concurrent.futures import ThreadPoolExecutor,as_completed
from PIL import Image
W=Path(__file__).resolve().parent; I=W/'intake'; BASE='https://omaverstas.com/api/v1/catalogue/items'; ROOT=W.parent.parent
manifest=json.loads((I/'manifest.json').read_text('utf-8-sig')); rows=[r for r in manifest['records'] if r['decision']=='replace']; byid={r['uuid']:r for r in rows}; ids=set(byid)
before=json.loads((W/'before-global4046.json').read_text()); beforeby={l:{r['id']:r for r in before[l]} for l in ('ru','en')}
prior=ROOT/'work/cover-replacements-20261207'; pv={r['item_id']:r for r in json.loads((prior/'verification/publication-verification.json').read_text())['items']}; pm={r['uuid']:r for r in json.loads((prior/'preflight/mapping-reviewed.json').read_text())['items']}
def now(): return datetime.now(timezone.utc).isoformat()
def error(e): return {'error_type':type(e).__name__,'status':getattr(e,'code',None)}
def get(url,locale='ru',binary=False):
 for attempt in range(3):
  try:
   req=urllib.request.Request(url,headers={'X-OMA-Locale':locale,'User-Agent':'OMA-fourseries-readonly-preflight/1'})
   with urllib.request.urlopen(req,timeout=45) as f: b=f.read()
   return b if binary else json.loads(b)
  except Exception:
   if attempt==2: raise
   time.sleep(.5*(attempt+1))
def stripurl(s):
 p=urllib.parse.urlsplit(s); return urllib.parse.urlunsplit((p.scheme,p.netloc,p.path,'',''))
def sanitize(v):
 if isinstance(v,dict): return {k:sanitize(x) for k,x in v.items()}
 if isinstance(v,list): return [sanitize(x) for x in v]
 if isinstance(v,str) and v.startswith(('https://','http://')): return stripurl(v)
 return v
def body(url,uid,kind):
 data=get(url,binary=True); p=W/('current-'+kind)/f'{uid}.webp'; p.parent.mkdir(exist_ok=True); p.write_bytes(data)
 with Image.open(io.BytesIO(data)) as im: fmt=im.format; dims=list(im.size)
 return {'checked_at':now(),'url_without_query':stripurl(url),'object_path':urllib.parse.urlsplit(url).path,'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'format':fmt,'dimensions':dims,'local_body_path':str(p.resolve())}
def details(uid):
 out={'uuid':uid,'checked_at':now()}
 for l in ('ru','en'):
  try:
   d=get(BASE+'/'+uid,l); out[l]=sanitize(d)
   if l=='ru' and d.get('primary_image'):
    try: out['detail_body']=body(d['primary_image']['url'],uid,'detail')
    except Exception as e: out['detail_body']=error(e)
  except Exception as e: out[l]=error(e)
 return out
def page(n):
 d=get(BASE+'?page_size=100&page='+str(n)); out=[]
 for pos,r in enumerate(d['items'],1):
  if r['id'] not in ids: continue
  rec={'uuid':r['id'],'page':n,'position_on_page':pos,'page_size':100,'total_items':d['total'],'checked_at':now(),'projection':sanitize(r),'media_id':(r.get('primary_image') or {}).get('media_id')}
  if r.get('primary_image'):
   try: rec['gallery_body']=body(r['primary_image']['url'],r['id'],'gallery')
   except Exception as e: rec['gallery_body']=error(e)
  out.append(rec)
 return {'page':n,'total':d['total'],'selected':out}
cache=W/'preflight-public-get-cache.json'; start=now(); detailsby={}; pages=[]; pagecount=math.ceil(before['counts']['ru']['expected_total']/100)
if cache.exists():
 c=json.loads(cache.read_text()); start=c['started_at']; detailsby=c['details']; pages=c['pages']
else:
 print(json.dumps({'phase':'fetch_start','targets':len(ids),'detail_locales':2,'gallery_and_detail_bodies':len(ids)*2,'pages':pagecount}),flush=True)
 with ThreadPoolExecutor(max_workers=8) as pool:
  fs={pool.submit(details,u):('detail',u) for u in sorted(ids)}; fs.update({pool.submit(page,n):('page',n) for n in range(1,pagecount+1)})
  done=0
  for f in as_completed(fs):
   kind,key=fs[f]
   try: rec=f.result()
   except Exception as e: rec={'uuid' if kind=='detail' else 'page':key,**error(e)}
   if kind=='detail': detailsby[key]=rec
   else: pages.append(rec)
   done+=1
   if done%50==0: print(json.dumps({'phase':'fetch_progress','completed_jobs':done,'jobs':len(fs)}),flush=True)
 cache.write_text(json.dumps({'started_at':start,'completed_at':now(),'signed_urls_persisted':False,'details':detailsby,'pages':pages},ensure_ascii=False,indent=2)+'\n')
galleries={}; duplicates=[]
for p in pages:
 for r in p.get('selected',[]):
  if r['uuid'] in galleries: duplicates.append(r['uuid'])
  galleries[r['uuid']]=r
def media(r): return (r.get('primary_image') or {}).get('media_id')
def identity_diffs(a,b):
 keys=('id','name','article_number','issue_number','colour_name','prototype_model','prototype_production_years','manufacturer','series','brand','scale','merged_into_id')
 return [{'field':k,'before':a.get(k),'current':b.get(k)} for k in keys if a.get(k)!=b.get(k)]
items=[]; plan=[]
for n,r in enumerate(rows,1):
 u=r['uuid']; d=detailsby.get(u,{}); ru=d.get('ru',{}); en=d.get('en',{}); g=galleries.get(u,{}); gb=g.get('gallery_body') or {}; db=d.get('detail_body') or {}; conflicts=[]
 for l,cur in [('ru',ru),('en',en)]:
  if cur.get('id')!=u: conflicts.append({'kind':'detail_identity_error','locale':l,'error_type':cur.get('error_type')})
  if cur.get('merged_into_id'): conflicts.append({'kind':'item_merged','locale':l,'merged_into_id':cur['merged_into_id']})
  if media(cur)!=g.get('media_id'): conflicts.append({'kind':'list_detail_media_mismatch','locale':l,'gallery':g.get('media_id'),'detail':media(cur)})
  diffs=identity_diffs(beforeby[l].get(u,{}),cur)
  if diffs: conflicts.append({'kind':'identity_changed_during_preflight','locale':l,'differences':diffs})
 for kind,b in [('gallery',gb),('detail',db)]:
  if not b.get('sha256'): conflicts.append({'kind':kind+'_body_read_failed','error_type':b.get('error_type')})
 for key in ('article_number','issue_number','colour_name','prototype_model','prototype_production_years','merged_into_id'):
  if ru.get(key)!=en.get(key): conflicts.append({'kind':'locale_identity_difference','field':key,'ru':ru.get(key),'en':en.get(key)})
 baseline=r['published_webp_sha256']; matchg=baseline==gb.get('sha256'); matchd=baseline==db.get('sha256'); current_media=g.get('media_id'); media_supplied=bool(r.get('published_media_id')); media_match=(current_media==r['published_media_id']) if media_supplied else None
 recon={'archive_published_media_id':r['published_media_id'],'current_media_id':current_media,'media_matches_archive':media_match,'archive_media_id_was_supplied':media_supplied,'archive_published_webp_sha256':baseline,'current_gallery_sha256':gb.get('sha256'),'current_detail_sha256':db.get('sha256'),'archive_hash_matches_gallery':matchg,'archive_hash_matches_detail':matchd,'archive_stale':not((not media_supplied or media_match) and (matchg or matchd)),'prior_owner328_overlap':u in pv}
 if not media_supplied and matchg: recon['classification']='archive_gallery_current_media_id_not_supplied'
 elif not media_supplied and matchd: recon['classification']='archive_detail_current_media_id_not_supplied'
 elif media_match and matchg: recon['classification']='archive_gallery_current'
 elif media_match and matchd: recon['classification']='archive_detail_current_gallery_is_different_derivative'
 elif u in pv:
  v=pv[u]; p=pm.get(u,{})
  recon.update({'prior_receipt_media_id':v.get('receipt_media_id'),'current_matches_prior_published_media':current_media==v.get('receipt_media_id'),'current_matches_prior_published_gallery':gb.get('sha256')==v.get('derivatives',{}).get('gallery',{}).get('actual_body_sha256'),'archive_media_matches_prior_prepublication_media':r['published_media_id']==p.get('expected_old_media_id'),'archive_hash_matches_prior_prepublication_gallery':baseline==p.get('expected_old_gallery_sha256')})
  if recon['current_matches_prior_published_media'] and recon['current_matches_prior_published_gallery'] and recon['archive_media_matches_prior_prepublication_media']: recon['classification']='stale_reconciled_prior_owner_publication'
  else: recon['classification']='archive_baseline_mismatch_unreconciled'
 else: recon['classification']='archive_baseline_mismatch_unreconciled'
 if recon['archive_stale']: conflicts.append({'kind':'archive_baseline_changed','classification':recon['classification'],'blocking_policy':'Requires reconciliation/current-cover review; not an automatic rejection of candidate.'})
 title_match= r['published_title'] in (ru.get('name'),en.get('name'))
 if not title_match: conflicts.append({'kind':'archive_published_title_changed','archive':r['published_title'],'current_ru':ru.get('name'),'current_en':en.get('name')})
 if str(r['issue'])!=str(ru.get('issue_number')): conflicts.append({'kind':'archive_issue_changed','archive':r['issue'],'current':ru.get('issue_number')})
 path=(I/r['png']).resolve(); sha=hashlib.sha256(path.read_bytes()).hexdigest()
 if sha!=r['png_sha256']: conflicts.append({'kind':'master_sha_mismatch'})
 item={'n':n,'scope':'fourseries','uuid':u,'series':r['series'],'issue':r['issue'],'archive_model':r['model'],'archive_published_title':r['published_title'],'current_name':ru.get('name'),'article_number':ru.get('article_number'),'issue_number':ru.get('issue_number'),'colour_name':ru.get('colour_name'),'new_master_filename':r['png'],'new_master_absolute_path':str(path),'new_master_sha256':sha,'expected_old_media_id':current_media,'current_media_id':current_media,'archive_published_media_id':r['published_media_id'],'current_gallery_sha256':gb.get('sha256'),'current_detail_sha256':db.get('sha256'),'gallery_actual_body_path':gb.get('local_body_path'),'detail_actual_body_path':db.get('local_body_path'),'gallery':gb,'detail':db,'observed_gallery_pageof':{'page':g.get('page'),'position_on_page':g.get('position_on_page'),'total_pages':pagecount,'page_size':100,'total_items':g.get('total_items'),'locale':'ru'},'current_ru':ru,'current_en':en,'archive_record':r,'reconciliation':recon,'metadata_comparison':{'published_title_matches_current_ru_or_en':title_match,'archive_article_number_baseline_present':False,'archive_colour_field_baseline_present':False,'series_is_packet_group_label_no_baseline_series_uuid':True},'source_proof':{'archive_generation_record_is_claim':True,'claimed_visual_inputs':r.get('generation',{}).get('visual_inputs',[]),'claimed_prompt_present':bool(r.get('generation',{}).get('generation_prompt')),'our_production_comparison':'Actual public list gallery and item detail image bytes fetched and SHA256-checked; current UUID/media and bilingual metadata compared. This does not independently attest historical generation dispatch.','review_previews_are_not_original_generation_input_proof':True},'conflicts':conflicts,'status':'requires_review' if conflicts else 'fresh'}
 items.append(item); plan.append({'scope':'fourseries','n':n,'item_id':u,'path':str(path),'sha256':sha,'expected_media_id':current_media,'expected_name':ru.get('name'),'prototype_granularity':(ru.get('primary_image') or {}).get('prototype_granularity'),'note':'','series':r['series'],'issue':r['issue'],'background_only':r['background_only']})
summary={'schema_version':1,'scope':'fourseries','started_at':start,'completed_at':now(),'mode':'Unauthenticated public GET only; no generation, browser, production writes or Git','signed_urls_persisted':False,'before_global_snapshot':str(W/'before-global4046.json'),'before_global_snapshot_sha256':hashlib.sha256((W/'before-global4046.json').read_bytes()).hexdigest(),'counts':{'manifest_records':len(manifest['records']),'targets':len(ids),'series':dict(Counter(r['series'] for r in rows)),'ru_detail_success':sum(d.get('ru',{}).get('id')==u for u,d in detailsby.items()),'en_detail_success':sum(d.get('en',{}).get('id')==u for u,d in detailsby.items()),'gallery_bodies':sum(bool(g.get('gallery_body',{}).get('sha256')) for g in galleries.values()),'detail_bodies':sum(bool(d.get('detail_body',{}).get('sha256')) for d in detailsby.values()),'public_total':before['counts']['ru']['expected_total'],'statuses':dict(Counter(r['status'] for r in items)),'reconciliations':dict(Counter(r['reconciliation']['classification'] for r in items)),'conflicts_by_kind':dict(Counter(c['kind'] for r in items for c in r['conflicts']))},'page_errors':[p for p in pages if p.get('error_type')],'duplicate_list_target_ids':duplicates,'items':items}
(W/'production-preflight.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n'); (W/'mapping-reviewed.json').write_text(json.dumps({'scope':'fourseries','started_at':start,'completed_at':summary['completed_at'],'signed_urls_persisted':False,'items':items},ensure_ascii=False,indent=2)+'\n')
pp=W/'publication-plan.json'
if pp.exists(): print('Publication plan already exists; not overwritten.',flush=True)
else: pp.write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in summary.items() if k!='items'},ensure_ascii=False,indent=2),flush=True)
