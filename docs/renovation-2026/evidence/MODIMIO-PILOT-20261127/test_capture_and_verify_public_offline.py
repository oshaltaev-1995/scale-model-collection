"""Independent MODIMIO full terminal capture test: public GETs mocked, no network.
Actual sealed232 source fields/actual created UUIDs/retained approved3 natives used.
Prefinal binding/ledger state is an IN-MEMORY fixture, never a real frozen proof.
"""
from pathlib import Path
from types import SimpleNamespace
from copy import deepcopy
from io import BytesIO
from unittest.mock import patch
import importlib.util,json,hashlib,sys
from PIL import Image
W=Path(__file__).resolve().parent
ADAPTER_LOAD_SHA=hashlib.sha256((W/'capture_and_verify_public.py').read_bytes()).hexdigest()
spec=importlib.util.spec_from_file_location('adapter',W/'capture_and_verify_public.py');a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
v=a.load_guard();h=v.reviewed_public_helpers();actual_read_bytes=Path.read_bytes
S=lambda b:hashlib.sha256(b).hexdigest();J=lambda n:json.loads(actual_read_bytes(W/n))
base=J('preflight-public-catalogue.json');plan=J('publication-plan-final232.json');review=J('source-review.json');seriesdoc=J('series-actual-publication.json');owner=J('owner-final232-readback.json');ledger=deepcopy(J('production-mutation-ledger.json'));expected=v.source_scope(plan,review,seriesdoc['series'],base)
ledger.update(state='ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION',publication_scope_sealed=True)
# Pick the already-accepted three actual native bindings, independent of later additions.
media_rows=J('media-plan-batch-01.json')['items']+J('media-plan-batch-02.json')['items'];assert len(media_rows)==3
selected={r['candidate_id'] for r in media_rows};combined=deepcopy(ledger['media'])
for r in J('production-media-receipts-batch02.json')['records']:
 r=deepcopy(r);r['media_id']=r.get('media_id',r['actual_media_id']);combined[r['candidate_id']]=r
ledger['media']={c:combined[c] for c in selected};assert len(ledger['media'])==3
mapping=v.actual_card_scope(ledger,expected);ownerhash=v.owner_scope(owner,expected,mapping)
media_plan={'status':'SEALED_TEST_FIXTURE_ONLY_ACCEPTED3','full_publication_plan_sha256':S(actual_read_bytes(W/'publication-plan-final232.json')),'items':media_rows}
required=['preflight-public-catalogue.json','preflight-old-series-ru-en.json','source-review.json','series-actual-publication.json','owner-final232-readback.json','publication-plan-final232.json','logo-independent-expected-body.json','logo-actual-owner-activation.json','logo-actual-public-ru-en.json']
BASE_FILES={str(W/n):actual_read_bytes(W/n) for n in required};BASE_FILES[str(W/'ledger-for-final-verification.json')]=(json.dumps(ledger,ensure_ascii=False,separators=(',',':'))+'\n').encode();BASE_FILES[str(W/'production-mutation-ledger.json')]=BASE_FILES[str(W/'ledger-for-final-verification.json')];BASE_FILES[str(W/'__test-media-plan.json')]=(json.dumps(media_plan,ensure_ascii=False,separators=(',',':'))+'\n').encode()
# Reproduce exact own expected logo only in memory with already-reviewed application code.
sys.path.insert(0,str(W.parent.parent/'backend/src'));from scale_model_collection import media_processing as processor
assert S(actual_read_bytes(W.parent.parent/'backend/src/scale_model_collection/media_processing.py'))=='ad8d0151505cec8e5023dcee28c3ec1c77e544ea958d0413e998ffc86772cb44'
asset=J('own-logos-and-names-preflight.json')['source_assets'][0];native=actual_read_bytes(Path(asset['path']));assert S(native)==asset['sha256']
settings=SimpleNamespace(media_max_input_bytes=30*1024**2,media_heif_enabled=True,media_max_dimension=16000,media_max_pixels=100_000_000)
processed=processor.process_image(native,'image/png',settings);logo=processor.normalize_logo_derivative(next(d for d in processed.derivatives if d.kind=='gallery')).body
assert S(logo)=='a6c9e0726d744be00cab49d1747a18ed965a7a4c0652684650e747f7952ec61e' and len(logo)==40854
fixture_images={}
for kind,dims in [('gallery',(960,640)),('detail',(1536,1024))]:
 b=BytesIO();Image.new('RGB',dims,(243,234,216)).save(b,format='WEBP',quality=82);fixture_images[kind]=b.getvalue()
network_attempts=[]
def NO_NETWORK(*args,**kwargs):network_attempts.append(1);raise AssertionError('NoHTTPallowed in offline capture guards')
h.urlopen=NO_NETWORK
results=[]
def run(name,fn,reject=False):
 try:fn()
 except (v.VerificationFailure,RuntimeError):
  if not reject:raise
 else:
  if reject:raise AssertionError('Expected fail-closed rejection: '+name)
 results.append({'name':name,'status':'PASS'})

def encode(j):return (json.dumps(j,ensure_ascii=False,separators=(',',':'))+'\n').encode()
def environment(mutator=None,tamper=None):
 files=dict(BASE_FILES)
 if mutator:mutator(files)
 pins={str(Path(p).relative_to(W)):S(raw) for p,raw in files.items() if p!=str(W/'production-mutation-ledger.json')}
 cfg={'status':'SEALED_ACTUAL_FINAL_INPUTS','pin_sha256':pins,'media_plan_filename':'__test-media-plan.json','media_count':3,'native_count':3,'generation_calls':0,'manufacturer_fields':J('manufacturer-plan.json')}
 binding=encode(cfg);files[str(W/'final-verifier-binding.json')]=binding
 if tamper:tamper(files)
 def read(path):return files.get(str(path),actual_read_bytes(path)) if str(path) not in files else files[str(path)]
 return files,cfg,binding,read

class Output:
 def __init__(self):self.body=None
 def exists(self):return False
 def write_text(self,s):self.body=s

def public_fixture(docs,old_changed=False):
 maker_fields=J('manufacturer-plan.json');ss=seriesdoc['series'];makerid=v.MAKER
 def from_projection(p):
  d={k:deepcopy(x) for k,x in p.items() if k not in ('manufacturer_id','manufacturer_name')};d['manufacturer']={'id':p['manufacturer_id'],'name':p['manufacturer_name']}
  if d['primary_image']:d['primary_image']['url']='https://fixture.invalid/old-media'
  return d
 live={loc:{r['id']:from_projection(r) for r in base['items_ru' if loc=='ru' else 'items']} for loc in ('ru','en')}
 for loc in ('ru','en'):
  if old_changed:next(iter(live[loc].values()))['updated_at']='CHANGED'
  for c,r in expected.items():
   f=r['catalogue_fields'];uid=mapping[c];sr=next(s for s in ss if s['id']==f['series_id']);row={k:deepcopy(f[k]) for k in ('article_number','issue_number','prototype_model','prototype_production_years','colour_name','release_date','aliases')}
   row.update(id=uid,name=f['display_name_'+loc],manufacturer={'id':makerid,'name':'MODIMIO'},brand=next((deepcopy(b) for b in base['brands'] if b['id']==f['brand_id']),None),scale=next(deepcopy(s) for s in base['scales'] if s['id']==f['scale_id']),series={'id':sr['id'],'manufacturer_id':makerid,'name':sr['display_name_'+loc]},created_at='2026-11-27T16:00:00Z',updated_at='2026-11-27T16:00:00Z',merged_into_id=None,merged_at=None,primary_image=None)
   if c in selected:row['primary_image']={'media_id':ledger['media'][c]['media_id'],'media_type':'image/webp','width':960,'height':640,'view_type':'main','content_kind':'prototype_illustration','prototype_granularity':'base_vehicle','alt_text':None,'attribution_required':False,'public_attribution':None,'url':'https://fixture.invalid/gallery'}
   live[loc][uid]=row
 old_series=docs['preflight-old-series-ru-en.json'];sr_live={}
 for loc in ('ru','en'):
  sr_live[loc]=[{**deepcopy(r),'logo_url':'https://fixture.invalid/old-logo' if r['public_logo_present'] else None} for r in old_series['series_'+loc]]
  for s in ss:sr_live[loc].append({k:s.get(k) for k in v.SERIES_FIELDS}|{'name':s['display_name_'+loc],'display_name':s['display_name_'+loc],'description':s['description_'+loc],'created_at':'2026-11-27T16:00:00Z','updated_at':'2026-11-27T16:00:00Z','logo_url':None})
 oldmakers={(r['locale'],r['manufacturer']['id']):r for r in base['manufacturer_details_ru_en']}
 rec=lambda route:{'offline_mock':True,'api_path':route,'http_status':200,'authenticated':False,'signed_url_persisted':False}
 def paged(route,locale='en',params=None):
  if route=='/items':rows=list(live[locale].values())
  elif route=='/series':rows=deepcopy(sr_live[locale])
  elif route=='/brands':rows=deepcopy(base['brands'])
  elif route=='/scales':rows=deepcopy(base['scales'])
  elif route=='/manufacturers':rows=[*deepcopy(base['generic_manufacturer_listing']),{'id':makerid}]
  else:raise AssertionError('Unexpected mock paged route '+route)
  return rows,[rec(route)]
 def get(route,locale='en',params=None):
  if route.startswith('/items/'):
   row=deepcopy(live[locale][route.rsplit('/',1)[1]])
   if row['primary_image']:row['primary_image'].update(width=1536,height=1024,url='https://fixture.invalid/detail')
   return row,rec(route)
  if route=='/items':return {'items':[deepcopy(r) for r in live[locale].values() if r['manufacturer']['id']==makerid and (r['article_number']==params['q'] or r['name']==params['q'])]},rec(route)
  if route.startswith('/series/'):
   sid=route.rsplit('/',1)[1];row=next(r for r in sr_live[locale] if r['id']==sid)
   return {'series':deepcopy(row),'manufacturer':{'id':makerid},'item_count':sum(r['catalogue_fields']['series_id']==sid for r in expected.values())},rec(route)
  if route.startswith('/manufacturers/'):
   mid=route.rsplit('/',1)[1]
   if mid!=makerid:
    o=oldmakers[(locale,mid)];m={**deepcopy(o['manufacturer']),'logo_url':'https://fixture.invalid/old-logo' if o['manufacturer']['public_logo_present'] else None}
    return {'manufacturer':m,'item_count':o['item_count'],'series':[]},rec(route)
   m={'id':makerid,'name':'MODIMIO','display_name':'MODIMIO','created_at':'2026-11-27T16:00:00Z','updated_at':'2026-11-27T16:00:00Z','description':maker_fields['description_'+locale],'logo_source_url':None,'logo_attribution':None,'item_count':0,'series_count':0,'is_catalogue_placeholder':False,'logo_url':'https://fixture.invalid/logo'}
   return {'manufacturer':m,'item_count':232,'series':[{'id':s['id']} for s in ss]},rec(route)
  raise AssertionError('Unexpected mock GET route '+route)
 def body(url,label,locale='en'):
  kind=url.rsplit('/',1)[1];raw=logo if kind=='logo' else fixture_images[kind]
  return raw,{'offline_mock':True,'http_status':200,'authenticated':False,'content_type':'image/webp','bytes':len(raw),'sha256':S(raw),'signed_url_persisted':False}
 return SimpleNamespace(paged=paged,get_json=get,item_projection=h.item_projection,maker_projection=h.maker_projection,fetch_bytes=body,inspect_image=h.inspect_image),body

def full_run(mutator=None,tamper=None,old_changed=False,code_end_changed=False):
 files,cfg,binding,read=environment(mutator,tamper)
 code_reads=[]
 def guarded_read(path):
  if code_end_changed and path==W/'capture_and_verify_public.py':
   code_reads.append(1)
   if len(code_reads)>1:return b'CODE-CHANGED-FIXTURE'
  return read(path)
 with patch.object(Path,'read_bytes',guarded_read),patch.object(a,'ADAPTER_REVIEWED',True),patch.object(a,'FINAL_BINDING_SHA256',S(binding)):
  actual_v,actual_cfg,docs,e,ids,gaps,oh=a.local_inputs();stub,body=public_fixture(docs,old_changed)
  out=Output()
  with patch.object(a,'load_guard',lambda:v),patch.object(v,'reviewed_public_helpers',lambda:stub),patch.object(h,'fetch_bytes',body):summary=a.verify(out)
  result=json.loads(out.body);assert result['status']=='PASS_PUBLIC_SCOPE' and len(result['new_item_checks'])==464 and len(result['series_checks'])==6 and len(result['maker_checks'])==38 and len(result['logo_checks'])==2
  assert result['published_new_items']==232 and result['actual_media_count']==3 and result['image_gaps']==229 and len(gaps)==229 and result['global_public_total']==2791
  assert sum(bool(r.get('derivatives')) for r in result['new_item_checks'])==3 and result['owner19_projection_sha256']==ownerhash
  return summary
run('unbound_adapter_refuses_before_network',lambda:a.local_inputs(),True)
run('positive_FULL_REAL_ADAPTER_terminal_pipeline_232_actualUUIDs_3native_local_proofs_mockGET_bodies',full_run)
run('missing_owner_proof_rejected',lambda:full_run(lambda files:files.pop(str(W/'owner-final232-readback.json'))),True)
run('wrong_input_SHA_rejected',lambda:full_run(tamper=lambda files:files.__setitem__(str(W/'source-review.json'),files[str(W/'source-review.json')]+b' ')),True)
run('changed_guard_source_code_rejected',lambda:full_run(tamper=lambda files:files.__setitem__(str(W/'verify_public_result.py'),b'CHANGED')),True)
def change_uuid(files):
 l=json.loads(files[str(W/'ledger-for-final-verification.json')]);l['new_items'][0]['id']='00000000-0000-0000-0000-000000000000';raw=encode(l);files[str(W/'ledger-for-final-verification.json')]=files[str(W/'production-mutation-ledger.json')]=raw
run('wrong_new_UUID_cannot_match_actual_Owner_hash',lambda:full_run(change_uuid),True)
def cross_series(files):
 p=json.loads(files[str(W/'publication-plan-final232.json')]);r=next(r for r in p['items'] if r['source_issue_key']=='SNA019');r['catalogue_fields']['series_id']=next(s['id'] for s in seriesdoc['series'] if s['key']=='NA');files[str(W/'publication-plan-final232.json')]=encode(p)
run('ordinary19_and_special19_cross_namespace_rejected',lambda:full_run(cross_series),True)
def partial_media(files):
 l=json.loads(files[str(W/'ledger-for-final-verification.json')]);l['media'].pop(next(iter(l['media'])));raw=encode(l);files[str(W/'ledger-for-final-verification.json')]=files[str(W/'production-mutation-ledger.json')]=raw
run('partial_actual_media_not_accepted_as_complete',lambda:full_run(partial_media),True)
run('old_public_fields_changed_rejected_by_REAL_capture',lambda:full_run(old_changed=True),True)
run('code_change_at_END_rejected_after_complete_mock_capture',lambda:full_run(code_end_changed=True),True)
assert not network_attempts
assert S(actual_read_bytes(W/'capture_and_verify_public.py'))==ADAPTER_LOAD_SHA,'Adapter changed while offline run was in flight; rerun required'
receipt={'schema':'MODIMIO_REAL_CAPTURE_ADAPTER_INDEPENDENT_OFFLINE_GUARDS_V1','status':'PASS_REAL_ADAPTER_FULL_MOCK_TERMINAL_PATH','tests':results,'tests_passed':len(results),'adapter_sha256':S(actual_read_bytes(W/'capture_and_verify_public.py')),'framework_sha256':S(actual_read_bytes(W/'verify_public_result.py')),'test_script_sha256':S(actual_read_bytes(Path(__file__))),'actual_sealed_source_rows':232,'actual_created_UUIDs_and_actual_Owner232_hash_used':True,'prefinal_binding_and_frozen_ledger_state_are_explicit_in_memory_fixtures':True,'accepted_actual_native_local_files_checked':3,'public_HTTP_and_item_image_bodies_are_mocks':True,'own_logo_exact_native_processor_body_reproduced_only_in_memory':True,'network_requests':0,'production_mutations':False,'final_actual_inputs_bound':False,'final_NET_run_performed':False}
p=W/'capture-adapter-independent-offline-guards.json';p.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n');print(json.dumps({'status':receipt['status'],'tests_passed':len(results),'adapter_sha256':receipt['adapter_sha256'],'receipt_sha256':S(actual_read_bytes(p)),'test_sha256':receipt['test_script_sha256']}))
