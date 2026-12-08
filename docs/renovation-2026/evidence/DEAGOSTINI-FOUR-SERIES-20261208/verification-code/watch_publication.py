from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
from collections import Counter
from io import BytesIO
from types import SimpleNamespace
import datetime,hashlib,json,math,re,sys,threading,time,urllib.request,urllib.error,uuid
from PIL import Image,ImageChops,ImageStat,ImageOps

REPO=Path('/Users/olegshaltaev/Code/scale-model-collection')
W=REPO/'work/deagostini-four-series-20261208';V=W/'verification';V.mkdir(exist_ok=True)
(V/'actual-webp').mkdir(exist_ok=True)
sys.path.insert(0,str(REPO/'backend/src'))
from scale_model_collection.media_processing import process_image,_normalise_colour,DERIVATIVE_QUALITY
plan=json.loads((W/'publication-plan.json').read_text());pmap={r['item_id']:r for r in plan}
baseline=json.loads((V/'global-before.json').read_text());bmap={r['id']:r for r in baseline['items']}
pageof=json.loads((W/'observed-pageof.json').read_text())
ru_base_path=V/'global-before-ru.json'
rubmap={r['id']:r for r in json.loads(ru_base_path.read_text())['items']} if ru_base_path.exists() else {}
lock=threading.Lock();results={};receipt_errors=[];last_summary=None;final_retry_count=0;missing_marker_reported=False
if (V/'publication-verification.json').exists():
 old=json.loads((V/'publication-verification.json').read_text())
 results={r['item_id']:r for r in old.get('items',[]) if r.get('status')=='pass'}
settings=SimpleNamespace(media_max_input_bytes=20*1024*1024,media_max_dimension=12000,media_max_pixels=50_000_000,media_heif_enabled=False)
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def log(row):
 with lock:
  with (V/'actual-get-log.jsonl').open('a') as f:f.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n')
def atomic(path,obj):
 tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n');tmp.replace(path)
def get(url,kind,item=None,locale=None):
 safe={'time':now(),'kind':kind,'item_id':item,'locale':locale}
 headers={'Accept':'application/json' if kind!='webp_body' else 'image/webp','Cache-Control':'no-cache','X-Oma-Locale':locale or 'en'}
 try:
  with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=45) as r:
   data=r.read();safe.update(http_status=r.status,response_bytes=len(data),response_sha256=hashlib.sha256(data).hexdigest(),content_type=r.headers.get('Content-Type',''))
  log(safe);return data
 except urllib.error.HTTPError as e:
  safe.update(http_status=e.code,error_type=type(e).__name__);log(safe);raise RuntimeError('HTTP_'+str(e.code)) from None
 except Exception as e:
  safe.update(error_type=type(e).__name__);log(safe);raise RuntimeError(type(e).__name__) from None

def clean_item(i):
 im=i.get('primary_image')
 return {'id':i['id'],'primary_media_id':im.get('media_id') if im else None,'name':i['name'],'article_number':i.get('article_number'),'issue_number':i.get('issue_number'),'colour_name':i.get('colour_name'),'manufacturer':{k:i['manufacturer'].get(k) for k in ('id','name','display_name')},'series':{k:i['series'].get(k) for k in ('id','name','manufacturer_id')} if i.get('series') else None,'brand':{k:i['brand'].get(k) for k in ('id','name')} if i.get('brand') else None,'scale':{k:i['scale'].get(k) for k in ('id','name','ratio')} if i.get('scale') else None,'prototype_model':i.get('prototype_model'),'prototype_production_years':i.get('prototype_production_years'),'release_date':i.get('release_date'),'merged_into_id':i.get('merged_into_id'),'catalogue_section':i.get('catalogue_section'),'primary_image':{k:im.get(k) for k in ('media_id','media_type','width','height','view_type','content_kind','prototype_granularity','alt_text','attribution_required','public_attribution')} if im else None}

def ledger():
 p=V/'authorized-metadata-ledger.json'
 if not p.exists():return []
 try:
  d=json.loads(p.read_text());return d if isinstance(d,list) else d.get('changes',[])
 except json.JSONDecodeError:return []
def authorized(item,field,before,after,locale):
 return any(r.get('item_id')==item and r.get('field')==field and r.get('before')==before and r.get('after')==after and r.get('locale','en')==locale for r in ledger())
def compare_metadata(old,new,item,locale='en'):
 changes=[]
 for field in ('name','article_number','issue_number','colour_name','manufacturer','series','brand','scale','prototype_model','prototype_production_years','release_date','merged_into_id','catalogue_section'):
  if old.get(field)!=new.get(field):changes.append({'field':field,'before':old.get(field),'after':new.get(field),'authorized':authorized(item,field,old.get(field),new.get(field),locale)})
 return changes

def mae(a,b):
 if a.size!=b.size:return None
 return sum(ImageStat.Stat(ImageChops.difference(a.convert('RGB'),b.convert('RGB'))).mean)/3

def validate_receipts(rows):
 out=[];seen=set();problems=[]
 for r in rows:
  receipt=r.get('receipt',{});item=receipt.get('item_id');n=r.get('n')
  if item not in pmap:problems.append({'n':n,'item_id':item,'error':'unexpected_receipt_item'});continue
  p=pmap[item];finger=(item,receipt.get('media_id'))
  if finger in seen:problems.append({'n':n,'item_id':item,'error':'duplicate_receipt'});continue
  seen.add(finger)
  if n!=p['n'] or r.get('scope')!=p['scope']:problems.append({'n':n,'item_id':item,'error':'receipt_plan_binding_mismatch'});continue
  if receipt.get('original_sha256')!=p['sha256']:problems.append({'n':n,'item_id':item,'error':'receipt_original_sha_mismatch'});continue
  if receipt.get('media_id')==bmap[item]['primary_media_id']:problems.append({'n':n,'item_id':item,'error':'receipt_did_not_replace_old_media'});continue
  try:
   if str(uuid.UUID(receipt.get('media_id','')))!=receipt['media_id']:raise ValueError()
  except (ValueError,TypeError):problems.append({'n':n,'item_id':item,'error':'invalid_receipt_media_id'});continue
  if not receipt.get('selection_fingerprint') or not receipt.get('publication_fingerprint'):problems.append({'n':n,'item_id':item,'error':'missing_receipt_fingerprint'});continue
  out.append(r)
 return out,problems

def verify(row):
 rec=row['receipt'];item=rec['item_id'];p=pmap[item];checks={};issues=[]
 result={'n':p['n'],'item_id':item,'receipt_media_id':rec['media_id'],'receipt_original_sha256':rec['original_sha256'],'verified_expected_master_sha256':p['sha256'],'verified_master_path':p['path'],'selection_fingerprint':rec['selection_fingerprint'],'publication_fingerprint':rec['publication_fingerprint'],'checked_at':now()}
 try:
  data=Path(p['path']).read_bytes();checks['local_master_sha_matches']=hashlib.sha256(data).hexdigest()==p['sha256']
  if not checks['local_master_sha_matches']:raise RuntimeError('master_changed')
  expected=process_image(data,'image/png',settings)
  expected_derivatives={x.kind:x for x in expected.derivatives}
  details={}
  for locale in ('ru','en'):
   d=json.loads(get('https://omaverstas.com/api/v1/catalogue/items/'+item,'public_detail',item,locale));details[locale]=d
   checks[locale+'_detail_item_id']=d['id']==item
   im=d.get('primary_image') or {}
   checks[locale+'_primary_media_id']=im.get('media_id')==rec['media_id']
   checks[locale+'_detail_dimensions']=(im.get('width'),im.get('height'))==(1536,1024)
   checks[locale+'_content_kind']=im.get('content_kind')=='prototype_illustration'
   checks[locale+'_prototype_granularity']=im.get('prototype_granularity')==p['prototype_granularity']
  clean={loc:clean_item(d) for loc,d in details.items()};result['public_details']=clean
  result['metadata_changes']=compare_metadata(bmap[item],clean['en'],item)
  checks['metadata_unchanged_or_authorized']=all(x['authorized'] for x in result['metadata_changes'])
  result['ru_metadata_changes']=compare_metadata(rubmap[item],clean['ru'],item,'ru') if item in rubmap else []
  checks['ru_metadata_unchanged_or_authorized']=all(x['authorized'] for x in result['ru_metadata_changes'])
  for fld in ('article_number','issue_number','colour_name'):
   checks['ru_en_'+fld+'_consistent']=clean['ru'][fld]==clean['en'][fld]
  for fld in ('manufacturer','series','brand','scale'):
   checks['ru_en_'+fld+'_id_consistent']=(clean['ru'][fld] or {}).get('id')==(clean['en'][fld] or {}).get('id')
  lst=json.loads(get(f'https://omaverstas.com/api/v1/catalogue/items?page={pageof[item]}&page_size=100','gallery_list_page',item,'en'))
  gal=next((x for x in lst['items'] if x['id']==item),None)
  if gal is None:raise RuntimeError('target_not_on_baseline_list_page')
  checks['gallery_item_id']=gal['id']==item;checks['gallery_media_id']=(gal.get('primary_image') or {}).get('media_id')==rec['media_id']
  checks['gallery_content_kind']=(gal.get('primary_image') or {}).get('content_kind')=='prototype_illustration'
  checks['gallery_prototype_granularity']=(gal.get('primary_image') or {}).get('prototype_granularity')==p['prototype_granularity']
  result['derivatives']={}
  for kind,im in (('gallery',gal.get('primary_image')),('detail',details['en'].get('primary_image'))):
   if not im or not im.get('url'):raise RuntimeError('missing_'+kind+'_url')
   body=get(im['url'],'webp_body',item,'en')
   with Image.open(BytesIO(body)) as actual:
    actual.load();fmt=actual.format;decoded=actual.convert('RGB');actualsize=actual.size
   derivative=expected_derivatives[kind]
   with Image.open(BytesIO(derivative.body)) as ref:ref.load();refdecoded=ref.convert('RGB')
   with Image.open(BytesIO(data)) as original:
    original.load();png=_normalise_colour(ImageOps.exif_transpose(original));png.thumbnail((960,960) if kind=='gallery' else (1600,1600),Image.Resampling.LANCZOS);png=png.convert('RGB')
   referror=mae(decoded,refdecoded);pngerror=mae(decoded,png)
   checks[kind+'_is_actual_webp']=fmt=='WEBP'
   checks[kind+'_dimensions']=actualsize==(derivative.width,derivative.height) and actualsize==(im['width'],im['height'])
   checks[kind+'_decoded_matches_process_image']=referror is not None and referror<=2.25
   checks[kind+'_decoded_matches_png_resize']=pngerror is not None and pngerror<=2.25
   bodypath=V/'actual-webp'/f'{p["n"]:03d}-{item}-{kind}.webp';bodypath.write_bytes(body)
   result['derivatives'][kind]={'actual_body_sha256':hashlib.sha256(body).hexdigest(),'actual_bytes':len(body),'format':fmt,'width':actualsize[0],'height':actualsize[1],'actual_vs_process_image_decoded_mae':referror,'actual_vs_png_resize_mae':pngerror,'expected_process_image_body_sha256':hashlib.sha256(derivative.body).hexdigest(),'local_reference_quality':DERIVATIVE_QUALITY,'local_reference_in_memory_only':True,'actual_body_path':str(bodypath)}
  issues=[k for k,v in checks.items() if not v]
 except Exception as e:issues.append(str(e) if isinstance(e,RuntimeError) else type(e).__name__)
 result['checks']=checks;result['issues']=issues;result['status']='pass' if not issues else 'flagged';return result

def summary(final=False):
 rows=sorted(results.values(),key=lambda x:x['n'])
 d={'updated_at':now(),'status':'pass' if len(rows)==len(plan) and all(x['status']=='pass' for x in rows) and not receipt_errors else 'in_progress' if not final else 'flagged','final':final,'expected_count':len(plan),'verified_count':len(rows),'pass_count':sum(x['status']=='pass' for x in rows),'flagged_count':sum(x['status']!='pass' for x in rows),'receipt_errors':receipt_errors,'signed_urls_persisted':False,'items':rows}
 atomic(V/'publication-verification.json',d)
 return d

def global_after(locale='en'):
 # Read-only global list, six concurrent requests, sanitized before persistence.
 def fetchpage(n):return json.loads(get(f'https://omaverstas.com/api/v1/catalogue/items?page={n}&page_size=100','global_after_list',locale=locale))
 first=fetchpage(1);pages={1:first}
 with ThreadPoolExecutor(max_workers=6) as pool:
  for f in as_completed([pool.submit(fetchpage,n) for n in range(2,math.ceil(first['total']/100)+1)]):
   d=f.result();pages[d['page']]=d
 items=[clean_item(i) for _,d in sorted(pages.items()) for i in d['items']]
 after={'phase':'after','locale':locale,'completed_at':now(),'total':first['total'],'page_size':100,'page_count':len(pages),'concurrency':6,'signed_urls_persisted':False,'items':items};atomic(V/('global-after.json' if locale=='en' else 'global-after-ru.json'),after)
 amap={x['id']:x for x in items};targets=set(pmap);beforemap=bmap if locale=='en' else rubmap;allbefore=set(beforemap);allafter=set(amap)
 metadata=[];non_target_media=[];target_media=[]
 for item in sorted(allbefore&allafter):
  changes=compare_metadata(beforemap[item],amap[item],item,locale)
  if changes:metadata.append({'item_id':item,'targeted':item in targets,'changes':changes})
  if item not in targets and beforemap[item]['primary_media_id']!=amap[item]['primary_media_id']:non_target_media.append({'item_id':item,'before':beforemap[item]['primary_media_id'],'after':amap[item]['primary_media_id']})
  if item in targets and beforemap[item]['primary_media_id']==amap[item]['primary_media_id']:target_media.append({'item_id':item,'error':'target_media_not_changed'})
 result={'checked_at':now(),'locale':locale,'before_total':len(beforemap),'after_total':len(amap),'target_count':len(targets),'non_target_count':len(allbefore-targets),'missing_ids':sorted(allbefore-allafter),'added_ids':sorted(allafter-allbefore),'non_target_primary_media_changes':non_target_media,'target_primary_media_unchanged':target_media if locale=='en' else [],'metadata_changes':metadata,'proof_boundary':'All non-target primary media bindings compared. Their image bodies were not downloaded in the baseline. Target derivatives are independently fetched and decoded.'}
 result['status']='pass' if not result['missing_ids'] and not result['added_ids'] and not non_target_media and (not target_media or locale=='ru') and all(c['authorized'] for x in metadata for c in x['changes']) else 'flagged'
 atomic(V/('global-comparison.json' if locale=='en' else 'global-comparison-ru.json'),result)
 return result

print(json.dumps({'watcher':'started','expected':len(plan),'baseline':len(bmap)}),flush=True)
while True:
 try:
  refreshed_plan=json.loads((W/'publication-plan.json').read_text())
  refreshed_map={r['item_id']:r for r in refreshed_plan}
  if set(refreshed_map)!=set(pmap):raise RuntimeError('Plan UUID set changed; refusing scope expansion')
  plan=refreshed_plan;pmap=refreshed_map
  for item,previous in list(results.items()):
   if previous.get('receipt_original_sha256')!=pmap[item]['sha256']:
    previous['status']='stale_plan';previous['issues']=['Expected master changed in root publication plan; requires matching new receipt and fresh GET verification']
 except json.JSONDecodeError:
  time.sleep(2);continue
 try:raw=json.loads((W/'owner5.json').read_text()) if (W/'owner5.json').exists() else []
 except json.JSONDecodeError:time.sleep(2);continue
 receipts,receipt_errors=validate_receipts(raw)
 pending=[r for r in receipts if r['receipt']['item_id'] not in results or results[r['receipt']['item_id']]['status']!='pass' or results[r['receipt']['item_id']]['receipt_media_id']!=r['receipt']['media_id']]
 if pending:
  with ThreadPoolExecutor(max_workers=3) as pool:
   for f in as_completed([pool.submit(verify,r) for r in pending]):
    res=f.result();results[res['item_id']]=res
  d=summary();current=(d['pass_count'],d['flagged_count'],len(receipt_errors))
  if current!=last_summary:print(json.dumps({'verified':d['verified_count'],'pass':d['pass_count'],'flagged':d['flagged_count'],'receipt_errors':receipt_errors,'flagged_items':[{'n':x['n'],'item_id':x['item_id'],'issues':x['issues']} for x in results.values() if x['status']!='pass']},ensure_ascii=False),flush=True);last_summary=current
 if (W/'publication-done.json').exists():
  try:
   latest_owner=json.loads((W/'owner5.json').read_text());latest_plan=json.loads((W/'publication-plan.json').read_text())
  except json.JSONDecodeError:
   time.sleep(2);continue
  if latest_owner!=raw or latest_plan!=plan:
   continue
  if len(receipts)<len(plan):
   if not missing_marker_reported:
    print(json.dumps({'final_marker_seen':True,'receipt_count':len(receipts),'expected':len(plan),'error':'missing_receipts_waiting_for_complete_collector'}),flush=True);missing_marker_reported=True
   summary();time.sleep(5);continue
  if (receipt_errors or any(x['status']!='pass' for x in results.values()) or len(results)!=len(plan)) and final_retry_count<2:
   final_retry_count+=1;time.sleep(5);continue
  d=summary(final=True);comparison=global_after();ru_comparison=global_after('ru') if rubmap else {'status':'baseline_unavailable'}
  print(json.dumps({'complete':True,'verified':d['verified_count'],'pass':d['pass_count'],'flagged':d['flagged_count'],'global_comparison':comparison['status'],'global_comparison_ru':ru_comparison['status'],'non_target_count':comparison['non_target_count']}),flush=True);break
 time.sleep(5)
