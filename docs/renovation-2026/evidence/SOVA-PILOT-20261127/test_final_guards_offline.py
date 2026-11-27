"""SOVA offline review: actual sealed74/source82; synthetic Owner/UUID/public bodies.

No network capability is used. The complete adapter pipeline runs inside a
temporary directory and fake transport. A fixture PASS is not production proof.
"""
import ast, copy, contextlib, hashlib, importlib.util, io, json, tempfile
from pathlib import Path
from types import SimpleNamespace

W=Path(__file__).resolve().parent
load=lambda n:json.loads((W/n).read_text())
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
spec=importlib.util.spec_from_file_location('sova_guards_offline',W/'verify_public_result.py')
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
spec=importlib.util.spec_from_file_location('sova_adapter_offline',W/'capture_and_verify_public.py')
adapter=importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter)
actual_helper=v.reviewed_public_helpers()  # definitions-only import, no request
assert digest(W/'verify_public_result.py')=='dd7dc86f77d19e9b3b64c0e5207554155f4c6345dec7f4711a0eb2a801588fb3'
assert digest(W/'capture_and_verify_public.py')=='f7a09f28bc89b80397cd6d440872c6ac0401b24aa09099d7912febd77cf49dd0'
checks=[]
def check(name,fn,reject=False):
    try:fn()
    except (v.VerificationFailure,KeyError,AssertionError,ValueError) as e:
        if not reject:raise
        checks.append({'name':name,'status':'PASS_REJECTED','type':type(e).__name__})
    else:
        assert not reject,name+' unexpectedly accepted'
        checks.append({'name':name,'status':'PASS_ACCEPTED'})
def change(obj,path,value):
    x=copy.deepcopy(obj);o=x
    for k in path[:-1]:o=o[k]
    o[path[-1]]=value;return x

raw=load('sealed-final-fields.json');source=load('root-final-source-disposition.json');b=load('preflight-public-catalogue.json')
assert digest(W/'sealed-final-fields.json')=='950fa8e721ed5e5be3a0d6891c5cd99b3ccf428bc544baf33be9611ed98bf5e8'
assert digest(W/'preflight-public-catalogue.json')==v.BASELINE_SHA256
assert b['total']==len(b['items'])==3008 and b['primary_media_reference_count']==1362
assert len({r['manufacturer']['id']for r in b['manufacturer_details_ru_en']})==24
assert len(b['generic_manufacturer_listing'])==15 and len(b['series_en'])==len(b['series_ru'])==14
plan={'status':raw['status'],'rows':raw['items']};disposition={**source,'hold_source_ids':source['no_new_card_source_ids']}
expected=v.source_scope(plan,disposition,b)
review=load('source82-final-factual-review.json')
assert len(review['rows'])==82 and {r['candidate_id']for r in review['rows']}==v.SOURCE_IDS
assert len(source['source_spelling_correction_notes'])==2 and len([t for t in source['source_to_cards'].values() if t])==76
assert len(expected)==74 and len(disposition['hold_source_ids'])==6
check('actual sealed74 and source82 exact74/6 with2supportnotes accepted',lambda:v.source_scope(plan,disposition,b))
check('all74 article/date/year/series/issue NULL',lambda:v.require(all(all(f[k]is None for k in ['article_number','release_date','prototype_production_years','prototype_production_years_source','series_id','issue_number'])for f in expected.values()),'Invented source metadata'))
held=disposition['hold_source_ids'][0]
check('source82 missing row rejected',lambda:v.source_scope(plan,change(disposition,['source_to_cards'],{k:a for k,a in source['source_to_cards'].items()if k!='SOVA-C-85863167BB35'}),b),True)
check('held source creates a card rejected',lambda:v.source_scope(plan,change(disposition,['source_to_cards',held],[next(iter(expected))]),b),True)
check('unapproved factory article rejected',lambda:v.source_scope(change(plan,['rows',0,'fields','article_number'],'unproven-sku'),disposition,b),True)
check('unapproved release date rejected',lambda:v.source_scope(change(plan,['rows',0,'fields','release_date'],'2026-11-23'),disposition,b),True)
check('unapproved series rejected',lambda:v.source_scope(change(plan,['rows',0,'fields','series_id'],'fake'),disposition,b),True)
check('unknown brand rejected',lambda:v.source_scope(change(plan,['rows',0,'fields','brand_id'],'fake'),disposition,b),True)
check('wrong manufacturer rejected',lambda:v.source_scope(change(plan,['rows',0,'fields','manufacturer_id'],'fake'),disposition,b),True)
ledger={'status':'ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION','publication_scope_sealed':True,'manufacturer':{'id':v.MAKER},'series_created':0,'generation_calls':0,'items':[{'candidate_id':c,'id':f'00000000-0000-4000-8000-{i:012d}','published_status_observed':True}for i,c in enumerate(expected,1)],'media':{}}
mapping=v.actual_card_scope(ledger,expected);inverse={uid:c for c,uid in mapping.items()}
vectors=[[uid,*[expected[inverse[uid]][k]for k in v.OWNER_FIELDS]]for uid in sorted(inverse)]
owner_sha=v.digest(json.dumps(vectors,ensure_ascii=False,separators=(',',':')).encode())
owner={'actual_browser_authenticated_GET':True,'mismatches':[],'checked_fields':list(v.OWNER_FIELDS),'exact_fields_checked':len(expected),'UUIDs':list(mapping.values()),'actual_owner_projection_sha256':owner_sha,'expected_exact_sealed_plan_projection_sha256':owner_sha}
check('synthetic complete Owner74 exact19 accepted',lambda:v.owner_scope(owner,expected,mapping))
check('missing Owner rejected',lambda:v.owner_scope(None,expected,mapping),True)
check('changed Owner19 hash rejected',lambda:v.owner_scope(change(owner,['actual_owner_projection_sha256'],'0'*64),expected,mapping),True)
check('partial actual UUID set rejected',lambda:v.actual_card_scope(change(ledger,['items'],ledger['items'][:-1]),expected),True)
check('duplicate actual UUID rejected',lambda:v.actual_card_scope(change(ledger,['items',1,'id'],ledger['items'][0]['id']),expected),True)
check('generation call rejected',lambda:v.actual_card_scope(change(ledger,['generation_calls'],1),expected),True)
check('explicit zero image scope accepted',lambda:v.media_scope([],{},mapping,b,{}))

actual_plans=load('approved-existing-image-plan.json')['rows']
actual_adoptions=load('root-media-visual-adoptions.json')['adoptions']
all_trace=load('existing-native-source-trace-final.json')['rows']
assert actual_plans==[] and actual_adoptions=={}
actual_ledger=load('production-mutation-ledger.json')
actual_mapping={r['candidate_id']:r['id']for r in actual_ledger['items']}
assert len(actual_mapping)==len(set(actual_mapping.values()))==74 and set(actual_mapping)==set(expected)
actual_owner_projection=v.owner_scope(load('owner-final-readback.json'),expected,actual_mapping)
check('actual rootOwner74 exact19 independently recomputed withoutnetwork',lambda:v.require(actual_owner_projection=='8bf441c1b8f30427cd0aeec109629bc7ed2f71f9f854364cfedbfdb68b6f24db','ActualOwner differs'))
check('actual explicit zero-media witnesses accepted',lambda:v.media_scope(actual_plans,actual_ledger['media'],actual_mapping,b,actual_adoptions))
check('actual empty approved-native scope accepted without WebP exception',lambda:v.native_original_scope(actual_plans,all_trace))
check('unplanned media rejected in zero scope',lambda:v.media_scope([],{'fake':{}},mapping,b,{}),True)
check('unadopted planned media rejected',lambda:v.media_scope([{'candidate_id':next(iter(mapping))}],{},mapping,b,{}),True)
check('unexpected root body adoption rejected',lambda:v.media_scope([],{},mapping,b,{'fake':{}}),True)
synthetic_plans=[];synthetic_media={};synthetic_adoptions={}
check('generic15 separate from24direct maker census accepted',lambda:v.generic_maker_scope(b,b['generic_manufacturer_listing']+[{'id':v.MAKER}]))
check('old fields changed rejected',lambda:v.preserve_old_items({'items':[{'id':'old','updated_at':'1'}]},[{'id':'old','updated_at':'2'}],[],'en'),True)
check('unbound framework rejects network entrypoint',v.verify,True)

def fixture_item(c,locale):
    f=expected[c]
    row={k:f[k]for k in ['article_number','issue_number','prototype_model','prototype_production_years','colour_name','release_date','aliases']}
    row.update(id=mapping[c],name=f['display_name_'+locale],manufacturer_id=v.MAKER,manufacturer_name='Советский Автобус (СОВА)'if locale=='ru'else'SOVA (Soviet Bus)',created_at='2026-11-27T00:00:00Z',updated_at='2026-11-27T00:00:00Z',merged_into_id=None,merged_at=None,series=None,primary_image=None)
    row['brand']=next(({'id':x['id'],'name':x['name']}for x in b['brands']if x['id']==f['brand_id']),None)
    row['scale']=next({k:x[k]for k in ['id','denominator','display_name']}for x in b['scales']if x['id']==f['scale_id'])
    return row
def unproject(row):
    row=copy.deepcopy(row);row['manufacturer']={'id':row.pop('manufacturer_id'),'name':row.pop('manufacturer_name')}
    if row['primary_image']is not None:row['primary_image']['url']='fixture://image/'+row['id']
    return row

class FakeTransport:
    item_projection=staticmethod(actual_helper.item_projection)
    maker_projection=staticmethod(actual_helper.maker_projection)
    def __init__(self,media=True,wrong_gallery=False,old_change=False):
        self.calls=[];self.image_calls=[];self.media=media;self.wrong_gallery=wrong_gallery
        self.logo=next(r for r in load('own-logos-and-names-preflight.json')['source_assets']if r['locale_file']=='ru')
        self.meta=load('manufacturer-plan.json');self.rows={}
        for loc,key in [('en','items'),('ru','items_ru')]:
            rows=copy.deepcopy(b[key])+[fixture_item(cid,loc)for cid in expected]
            if media:
                for cid,record in synthetic_media.items():
                    image={'media_id':record['media_id'],'media_type':'image','width':960,'height':640,'view_type':None,'content_kind':'prototype_illustration','prototype_granularity':'base_vehicle','alt_text':None,'attribution_required':False,'public_attribution':None}
                    next(r for r in rows if r['id']==mapping[cid])['primary_image']=image
            if old_change:rows[0]['updated_at']='UNAPPROVED_CHANGE'
            self.rows[loc]=rows
    def paged(self,path,locale='en',params=None):
        self.calls.append((path,locale));rs=[{'offline_fixture':True,'api_path':path,'locale':locale}]
        if path=='/items':
            rows=self.rows[locale]
            if params:
                rows=[r for r in rows if r['manufacturer_id']==v.MAKER and r['name']==params['q']]
            result=[unproject(r)for r in rows]
            if params and self.wrong_gallery:result[0]['primary_image']['media_id']='BAD'
            return result,rs
        if path=='/series':return copy.deepcopy(b['series_'+locale]),rs
        if path in ('/brands','/scales'):return copy.deepcopy(b[path[1:]]),rs
        if path=='/manufacturers':return copy.deepcopy(b['generic_manufacturer_listing'])+[{'id':v.MAKER}],rs
        raise AssertionError('Unmocked path '+path)
    def get_json(self,path,locale='en',params=None):
        self.calls.append((path,locale));rs={'offline_fixture':True,'api_path':path,'locale':locale}
        if path.startswith('/items/'):
            row=unproject(next(r for r in self.rows[locale]if r['id']==path.split('/')[-1]))
            if row['primary_image']:row['primary_image'].update(width=1536,height=1024)
            return row,rs
        if path.startswith('/manufacturers/'):
            uid=path.split('/')[-1]
            if uid==v.MAKER:
                f={'id':uid,'name':self.meta['display_name_'+locale],'display_name':self.meta['display_name_'+locale],'description':self.meta['description_'+locale],'created_at':'fixture','updated_at':'fixture','logo_source_url':None,'logo_attribution':None,'item_count':0,'series_count':0,'is_catalogue_placeholder':False,'logo_url':'fixture://logo'}
                return {'manufacturer':f,'item_count':len(expected),'series':[]},rs
            old=next(r for r in b['manufacturer_details_ru_en']if r['locale']==locale and r['manufacturer']['id']==uid)
            f=copy.deepcopy(old['manufacturer']);f['logo_url']='fixture://old-logo'if f.pop('public_logo_present')else None
            return {'manufacturer':f,'item_count':old['item_count']},rs
        raise AssertionError('Unmocked path '+path)
    def inspect_image(self,url,**kwargs):
        assert url.startswith('fixture://');self.image_calls.append(url)
        return {'offline_fixture_body':True,'dimensions':kwargs['expected_dimensions'],'sha256':self.logo['expected_logo_sha256']if url=='fixture://logo'else'fixture','bytes':self.logo['expected_logo_byte_size']if url=='fixture://logo'else 1}

def full_pipeline(media=True,tamper=None,wrong_gallery=False,old_change=False):
    # No original W file is modified; fixture copies and PASS result are deleted.
    with tempfile.TemporaryDirectory(prefix='sova-offline-pipeline-')as td:
        tw=Path(td)
        for name in adapter.MANDATORY:
            pth=W/name
            if pth.exists():(tw/name).write_bytes(pth.read_bytes())
        fixture_docs={'owner-final-readback.json':owner,'approved-existing-image-plan.json':{'rows':synthetic_plans if media else[]},'root-media-visual-adoptions.json':{'adoptions':synthetic_adoptions if media else{}},'existing-native-source-trace-final.json':{'rows':all_trace if media else[]},'existing-media-audit-final.json':{'offline_fixture':True}}
        for name,doc in fixture_docs.items():(tw/name).write_text(json.dumps(doc,ensure_ascii=False))
        intake=load('input-integrity.json')
        for row in intake['members']:
            name='research-input/'+row['path'];dest=tw/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((W/name).read_bytes())
        fl=copy.deepcopy(ledger);fl['logo']=load('logo-actual-owner-activation.json');fl['media']=synthetic_media if media else{}
        names=set(adapter.MANDATORY)|{'research-input/'+r['path']for r in intake['members']}
        fl['final_verification_inputs']={name:digest(tw/name)for name in names}
        (tw/'production-mutation-ledger.json').write_text(json.dumps(fl))
        if tamper:(tw/'sealed-final-fields.json').write_text('changed after pin')
        fake=FakeTransport(media,wrong_gallery,old_change)
        old_work=adapter.W;old_import=adapter.importlib;old_helper=v.reviewed_public_helpers
        adapter.W=tw;v.reviewed_public_helpers=lambda:fake
        # Preserve real guard definitions; intercept only the adapter's import.
        adapter.importlib=SimpleNamespace(util=SimpleNamespace(spec_from_file_location=lambda *a:SimpleNamespace(loader=SimpleNamespace(exec_module=lambda m:None)),module_from_spec=lambda s:v))
        try:
            with contextlib.redirect_stdout(io.StringIO()):adapter.main()
            out=json.loads((tw/'final-public-verification-actual.json').read_text())
            assert out['status']=='PASS_PUBLIC_SCOPE'and out['new_item_count']==74 and out['new_primary_media_count']==(len(synthetic_media) if media else 0)
            assert len(out['remaining_image_gap_candidate_ids'])==74-(len(synthetic_media) if media else 0)
            assert len(out['detail_checks'])==148 and len(out['maker_checks'])==50
            assert len(fake.image_calls)==(2+4*len(synthetic_media) if media else 2)
            assert out['old_3008_items_exact_RU_EN']is True
        finally:
            adapter.W=old_work;adapter.importlib=old_import;v.reviewed_public_helpers=old_helper

check('complete zero-media pipeline reaches final PASS',lambda:full_pipeline(media=False))
check('full pipeline rejects changed pinned source bytes before fake transport',lambda:full_pipeline(tamper=True),True)
check('full pipeline rejects altered old public timestamp',lambda:full_pipeline(old_change=True),True)
receipt={'status':'PASS_OFFLINE_ACTUAL_SOURCE_SYNTHETIC_PUBLICATION_ONLY','tests_passed':len(checks),'tests':checks,'framework_sha256':digest(W/'verify_public_result.py'),'capture_adapter_sha256':digest(W/'capture_and_verify_public.py'),'test_helper_sha256':digest(Path(__file__)),'actual_sealed_fields_sha256':digest(W/'sealed-final-fields.json'),'source_disposition_sha256':digest(W/'root-final-source-disposition.json'),'baseline_sha256':digest(W/'preflight-public-catalogue.json'),'actual_source_scope':{'source_groups':82,'approved_cards':74,'HOLD_sources':6,'transcription_support_notes':2,'confirmed_aliases':0,'article_count':0},'actual_owner74_recomputed_sha256':actual_owner_projection,'fixture_limits':'Actual sealed74/source82, old3008 baseline and actual Owner74 hash independently recomputed. All44 extracted source bytes copied/pinned. Current media scope explicitly0; rejected legacy WebP not adopted and no native-positive branch exercised here. Complete adapter mock pipeline uses synthetic UUIDs, frozen-state and public bodies in deleted tempdirs. No actual final anonymous capture claimed.','final_actual_inputs_bound':False,'HTTP_requests':0,'production_mutations':False}
target=W/'verifier-offline-guards.json';target.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'status':receipt['status'],'tests_passed':len(checks),'framework_sha256':receipt['framework_sha256'],'capture_adapter_sha256':receipt['capture_adapter_sha256'],'receipt_sha256':digest(target)}))
