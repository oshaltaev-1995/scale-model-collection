"""Offline ALF guards: actual sealed69 fields, synthetic Owner/UUID/media only."""
import ast,copy,hashlib,importlib.util,json
from pathlib import Path
W=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('alf_guard_review',W/'verify_public_result.py')
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
load=lambda n:json.loads((W/n).read_text())
checks=[]
def check(name,fn,reject=False):
    try:fn()
    except (v.VerificationFailure,KeyError) as e:
        if not reject:raise
        checks.append({'name':name,'status':'PASS_REJECTED','type':type(e).__name__})
    else:
        assert not reject,name+' unexpectedly accepted'
        checks.append({'name':name,'status':'PASS_ACCEPTED'})
def change(obj,path,value):
    x=copy.deepcopy(obj);n=x
    for k in path[:-1]:n=n[k]
    n[path[-1]]=value;return x
raw=load('sealed-final-fields.json');source=load('root-final-source-disposition.json');b=load('preflight-public-catalogue.json')
assert v.digest((W/'sealed-final-fields.json').read_bytes())=='f43ab8a3271f316d524623c2565a69b794e299d2c8e6bce5b68d3bcd3e42c2cd'
assert v.digest((W/'preflight-public-catalogue.json').read_bytes())==v.BASELINE_SHA256
proposal=load('confirmed69-field-review-proposal-v1.json');prop={r['candidate_id']:r['catalogue_fields']for r in proposal['items']}
# Explicit root pre-publication correction after personally reading РУКАВНЫЙ
# on the actual miniature. Preserve the raw PRM-43 retailer claim in source audit.
assert 'РУКАВНЫЙ' in load('source112-final-factual-review.json')['root_overrides']['ALF-C0098']
prop['ALF-C0098']=dict(prop['ALF-C0098'],name='ALF — ZIS-151 fire hose vehicle',
    display_name_ru='ЗИС-151, рукавный пожарный автомобиль',display_name_en='ZIS-151 fire hose vehicle',
    description_ru='Коллекционная модель ALF в масштабе 1:43. ЗИС-151, рукавный пожарный автомобиль.',
    description_en='ALF collectible model in 1:43 scale. ZIS-151 fire hose vehicle.',prototype_model='ZIS-151')
assert len(raw['items'])==69 and {r['candidate_id']for r in raw['items']}==set(prop)
for row in raw['items']:
    assert row['fields']==dict(prop[row['candidate_id']],prototype_production_years_source=None)
assert sum(row['fields']['brand_id']is None for row in raw['items'])==26
assert b['total']==len(b['items'])==2854 and b['primary_media_reference_count']==1356
assert len({r['manufacturer']['id']for r in b['manufacturer_details_ru_en']})==21
assert len(b['generic_manufacturer_listing'])==12 and len(b['series_en'])==14
plan={'status':raw['status'],'rows':raw['items']};disposition={**source,'hold_source_ids':source['no_new_card_source_ids']}
expected=v.source_scope(plan,disposition,b)
check('actual sealed69 +actual112 source relation',lambda:v.source_scope(plan,disposition,b))
check('source100 explicitly supports086 rather than another card',lambda:v.require(source['source_to_cards']['ALF-C0100']==['ALF-C0086']and source['alias_source_ids']=={'ALF-C0100':'ALF-C0086'},'Alias changed'))
check('69proposal exact plus NULLyears-source and six adopted C98 text fields',lambda:v.require(all(r['fields']==dict(prop[r['candidate_id']],prototype_production_years_source=None)for r in raw['items']),'Typed fields changed'))
check('partial source set rejected',lambda:v.source_scope(plan,change(disposition,['source_to_cards'],{k:a for k,a in source['source_to_cards'].items()if k!='ALF-C0112'}),b),True)
held=source['no_new_card_source_ids'][0]
check('held source creates card rejected',lambda:v.source_scope(plan,change(disposition,['source_to_cards',held],[next(iter(expected))]),b),True)
check('explained alias removed rejected',lambda:v.source_scope(plan,change(disposition,['source_to_cards','ALF-C0100'],[]),b),True)
check('unapproved factory article rejected',lambda:v.source_scope(change(plan,['rows',0,'fields','article_number'],'ALF001'),disposition,b),True)
check('unapproved release date rejected',lambda:v.source_scope(change(plan,['rows',0,'fields','release_date'],'2001-01-01'),disposition,b),True)
check('unapproved series rejected',lambda:v.source_scope(change(plan,['rows',0,'fields','series_id'],'fake'),disposition,b),True)
check('unapproved brand UUID rejected',lambda:v.source_scope(change(plan,['rows',0,'fields','brand_id'],'fake'),disposition,b),True)
ledger={'status':'ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION','publication_scope_sealed':True,'manufacturer':{'id':v.MAKER},'series_created':0,'generation_calls':0,'items':[{'candidate_id':c,'id':f'00000000-0000-4000-8000-{i:012d}','published_status_observed':True}for i,c in enumerate(expected,1)],'media':{}}
mapping=v.actual_card_scope(ledger,expected)
inverse={uid:c for c,uid in mapping.items()};vectors=[[uid,*[expected[inverse[uid]][k]for k in v.OWNER_FIELDS]]for uid in sorted(inverse)]
owner_sha=v.digest(json.dumps(vectors,ensure_ascii=False,separators=(',',':')).encode())
owner={'actual_browser_authenticated_GET':True,'mismatches':[],'checked_fields':list(v.OWNER_FIELDS),'exact_fields_checked':len(expected),'UUIDs':list(mapping.values()),'actual_owner_projection_sha256':owner_sha,'expected_exact_sealed_plan_projection_sha256':owner_sha}
check('synthetic complete Owner69 exact19 accepted',lambda:v.owner_scope(owner,expected,mapping))
check('missing Owner rejected',lambda:v.owner_scope(None,expected,mapping),True)
check('altered Owner hash rejected',lambda:v.owner_scope(change(owner,['actual_owner_projection_sha256'],'0'*64),expected,mapping),True)
check('partial actual IDs rejected',lambda:v.actual_card_scope(change(ledger,['items'],ledger['items'][:-1]),expected),True)
check('duplicate actual UUID rejected',lambda:v.actual_card_scope(change(ledger,['items',1,'id'],ledger['items'][0]['id']),expected),True)
check('generation rejected',lambda:v.actual_card_scope(change(ledger,['generation_calls'],1),expected),True)
check('explicit zero media accepted',lambda:v.media_scope([],{},mapping,b,{}))
trace=next(r for r in load('existing-native-source-trace-final.json')['rows']if r.get('canonical_native'))
c=next(iter(expected));p={'candidate_id':c,'target_actual_uuid':mapping[c],'source_item_id':trace['source_item_id'],'source_media_id':trace['source_media_id'],'source_original_sha256':trace['canonical_native']['sha256'],'upload_path':trace['canonical_native']['path'],'content_kind':'prototype_illustration','prototype_granularity':'base_vehicle','rights_basis':'generated','new_generation_allowed':False}
a={c:{'target_item_id':mapping[c],'media_id':'11111111-1111-4111-8111-111111111111','original_sha256':p['source_original_sha256'],'source_item_id':p['source_item_id'],'source_media_id':p['source_media_id'],'published_status_observed':True,'actual_owner_original_sha_witness':True}}
adoption={c:{'accepted':True,**{k:p[k]for k in ('source_item_id','source_media_id','source_original_sha256')}}}
check('synthetic nonzero media relational guard accepted',lambda:v.media_scope([p],a,mapping,b,adoption))
check('partial media rejected',lambda:v.media_scope([p],{},mapping,b,adoption),True)
check('wrong originalSHA rejected',lambda:v.media_scope([p],change(a,[c,'original_sha256'],'0'*64),mapping,b,adoption),True)
check('unapproved body adoption rejected',lambda:v.media_scope([p],a,mapping,b,{}),True)
check('exact retained nativeSHA/technical/pointer guard accepted withoutbodyapproval',lambda:v.native_original_scope([p],[trace]))
check('changed native expectedSHA rejected',lambda:v.native_original_scope([change(p,['source_original_sha256'],'0'*64)],[trace]),True)
check('generic12 separate from21knownmaker census',lambda:v.generic_maker_scope(b,b['generic_manufacturer_listing']+[{'id':v.MAKER}]))
check('old public field change rejected',lambda:v.preserve_old_items({'items':[{'id':'old','updated_at':'1'}]},[{'id':'old','updated_at':'2'}],[],'en'),True)
check('UNBOUNDframework cannot make HTTP request',v.verify,True)
adapter=(W/'capture_and_verify_public.py').read_text();tree=ast.parse(adapter)
# Exercise the real nested capture function in an isolated synthetic context.
# The fake transport has no network capability and accepts only fixture URLs.
card_node=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='card_read')
class FakeTransport:
    def __init__(self,media_change=None):
        self.bodies=[]
        self.detail={'id':mapping[c],'primary_image':{'media_id':a[c]['media_id'],'width':1536,'height':1024,'content_kind':'prototype_illustration','prototype_granularity':'base_vehicle','url':'fixture://detail'}}
        self.gallery=copy.deepcopy(self.detail);self.gallery['primary_image'].update(width=960,height=640,url='fixture://gallery')
        if media_change:self.gallery['primary_image'].update(media_change)
    def get_json(self,path,locale):return copy.deepcopy(self.detail),{'fixture':True}
    def paged(self,path,locale,params):return [copy.deepcopy(self.gallery)],[{'fixture':True}]
    def item_projection(self,row):
        x=copy.deepcopy(row);x['primary_image'].pop('url');return x
    def inspect_image(self,url,**kwargs):
        assert url.startswith('fixture://');self.bodies.append(url);return {'synthetic_body':True}
def captured_card(media_change=None):
    h=FakeTransport(media_change);listed=h.item_projection(h.detail)
    listed['primary_image'].update(width=960,height=640)
    namespace={'h':h,'inverse':{mapping[c]:c},'census':{'items':[listed]},'gaps':set(),'expected':expected,'maker':v.MAKER,'ledger':{'media':a}}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[card_node],type_ignores=[])),'<isolated-real-card-reader>','exec'),namespace)
    result=namespace['card_read'](('en',mapping[c]));assert len(h.bodies)==2
    return result
check('real nonzero cardcapture positive with synthetic GET/bodies',captured_card)
def reject_capture(change):
    try:captured_card(change)
    except AssertionError:return
    raise RuntimeError('Bad gallery unexpectedly accepted')
check('real capture rejects different refreshed mediaUUID',lambda:reject_capture({'media_id':'wrong'}))
check('real capture rejects wrong refreshed gallerydimensions',lambda:reject_capture({'width':320,'height':213}))
check('real capture rejects changed imagecontent label',lambda:reject_capture({'prototype_granularity':'exact_modification'}))
receipt={'status':'PASS_OFFLINE_ACTUAL_SOURCE_FIELDS_ONLY','tests_passed':len(checks),'tests':checks,'framework_sha256':v.digest((W/'verify_public_result.py').read_bytes()),'capture_adapter_sha256':v.digest((W/'capture_and_verify_public.py').read_bytes()),'test_helper_sha256':v.digest(Path(__file__).read_bytes()),'actual_sealed_fields_sha256':v.digest((W/'sealed-final-fields.json').read_bytes()),'source_disposition_sha256':v.digest((W/'root-final-source-disposition.json').read_bytes()),'actual_source_scope':{'source_groups':112,'approved_plan_cards':69,'HOLD_sources':42,'alias_sources':1,'brand_NULL':26},'fixture_limits':'Actual source/field/native bytes; SYNTHETIC UUIDs, Owner hash, media and visual adoption. No final actual Owner/publication/media proof is claimed.','final_actual_inputs_bound':False,'HTTP_requests':0,'production_mutations':False}
target=W/'verifier-offline-guards.json';target.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:receipt[k]for k in ['status','tests_passed','framework_sha256','capture_adapter_sha256']}))
