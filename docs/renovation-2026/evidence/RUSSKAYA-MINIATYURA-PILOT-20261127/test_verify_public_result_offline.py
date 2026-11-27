"""Pure offline fixtures. Actual proposed fields; SYNTHETIC UUIDs and media.

No HTTP helper is called, no production proof is created or claimed.
"""
import copy, importlib.util, json, tempfile
from pathlib import Path
W=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('rm_guards',W/'verify_public_result.py')
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
results=[]
def check(name,fn,reject=False):
    try: fn()
    except (v.VerificationFailure,KeyError) as error:
        if not reject: raise
        results.append({'name':name,'status':'PASS_REJECTED','failure_type':type(error).__name__})
    else:
        assert not reject,name+' unexpectedly accepted'
        results.append({'name':name,'status':'PASS_ACCEPTED'})
def modified(obj,path,value):
    x=copy.deepcopy(obj); node=x
    for key in path[:-1]:node=node[key]
    node[path[-1]]=value;return x
b=json.loads((W/'preflight-public-catalogue.json').read_text())
proposal=json.loads((W/'publication-field-proposal9-v2.json').read_text())
plan={'status':'SEALED_SYNTHETIC_FIXTURE_NOT_PRODUCTION','rows':[{'candidate_id':r['candidate_id'],'fields':r['catalogue_fields']} for r in proposal['items']]}
source={s:[] for s in v.SOURCE_IDS}
for r in proposal['items']:source[r['source_record_id']].append(r['candidate_id'])
for s,t in [('RM-C002','RM-C001'),('RM-C007','RM-C006'),('RM-C015','RM-C012')]:source[s]=[t]
disposition={'source_rows':15,'approved_candidate_ids':[r['candidate_id'] for r in plan['rows']],
             'hold_source_ids':[s for s,t in source.items() if not t],'source_to_cards':source}
expected=v.source_scope(plan,disposition,b)
ledger={'status':'ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION','publication_scope_sealed':True,
        'manufacturer':{'id':v.MAKER},'series_created':0,'generation_calls':0,'media':{},
        'items':[{'candidate_id':c,'id':f'00000000-0000-4000-8000-{i:012d}','published_status_observed':True} for i,c in enumerate(expected,1)]}
mapping=v.actual_card_scope(ledger,expected);inverse={uid:c for c,uid in mapping.items()}
vectors=[[uid,*[expected[inverse[uid]][k] for k in v.OWNER_FIELDS]] for uid in sorted(inverse)]
ownerhash=v.digest(json.dumps(vectors,ensure_ascii=False,separators=(',',':')).encode())
owner={'actual_browser_authenticated_GET':True,'mismatches':[],'checked_fields':list(v.OWNER_FIELDS),
       'exact_fields_checked':len(expected),'UUIDs':list(mapping.values()),'actual_owner_projection_sha256':ownerhash,
       'expected_exact_sealed_plan_projection_sha256':ownerhash}
check('real proposed fields / synthetic complete Owner19',lambda:v.owner_scope(owner,expected,mapping))
check('one source supports two real body configurations',lambda:v.source_scope(plan,disposition,b))
check('historical unsealed proposal rejected',lambda:v.source_scope(modified(plan,['status'],'DRAFT'),disposition,b),True)
check('missing source rejected',lambda:v.source_scope(plan,modified(disposition,['source_to_cards'],{k:a for k,a in source.items() if k!='RM-C015'}),b),True)
check('held source creation rejected',lambda:v.source_scope(plan,modified(disposition,['source_to_cards','RM-C004'],['RM-C001']),b),True)
check('derived card without source rejected',lambda:v.source_scope(plan,modified(disposition,['source_to_cards','RM-C008'],['RM-C008']),b),True)
check('wrong maker rejected',lambda:v.source_scope(modified(plan,['rows',0,'fields','manufacturer_id'],'wrong'),disposition,b),True)
check('unexpected series rejected',lambda:v.source_scope(modified(plan,['rows',0,'fields','series_id'],'wrong'),disposition,b),True)
check('missing Owner rejected',lambda:v.owner_scope(None,expected,mapping),True)
check('changed Owner hash rejected',lambda:v.owner_scope(modified(owner,['actual_owner_projection_sha256'],'0'*64),expected,mapping),True)
check('partial ledger rejected',lambda:v.actual_card_scope(modified(ledger,['items'],ledger['items'][:-1]),expected),True)
check('repeated actual UUID rejected',lambda:v.actual_card_scope(modified(ledger,['items',1,'id'],ledger['items'][0]['id']),expected),True)
check('generation forbidden',lambda:v.actual_card_scope(modified(ledger,['generation_calls'],1),expected),True)
check('explicit zero media accepted',lambda:v.media_scope([],{},mapping,b,{}))
donor=next(r for r in b['items'] if r['primary_image'])
c=next(iter(expected));p={'candidate_id':c,'target_actual_uuid':mapping[c],'source_item_id':donor['id'],
 'source_media_id':donor['primary_image']['media_id'],'source_original_sha256':'a'*64,
 'content_kind':'prototype_illustration','prototype_granularity':'base_vehicle','rights_basis':'generated','new_generation_allowed':False}
a={c:{'target_item_id':mapping[c],'media_id':'11111111-1111-4111-8111-111111111111','published_status_observed':True,
 'actual_owner_original_sha_witness':True,'original_sha256':p['source_original_sha256'],
 'source_item_id':p['source_item_id'],'source_media_id':p['source_media_id']}}
adopt={c:{'accepted':True,**{k:p[k] for k in ('source_item_id','source_media_id','source_original_sha256')}}}
check('explicit nonzero synthetic media accepted',lambda:v.media_scope([p],a,mapping,b,adopt))
check('partial media rejected',lambda:v.media_scope([p],{},mapping,b,adopt),True)
check('wrong donor media rejected',lambda:v.media_scope([modified(p,['source_media_id'],'wrong')],a,mapping,b,adopt),True)
check('wrong original SHA rejected',lambda:v.media_scope([p],modified(a,[c,'original_sha256'],'b'*64),mapping,b,adopt),True)
check('missing visual adoption rejected',lambda:v.media_scope([p],a,mapping,b,{}),True)
check('old item changed rejected',lambda:v.preserve_old_items({'items':[{'id':'old','updated_at':'1'}]},[{'id':'old','updated_at':'2'}],[],'en'),True)
check('old items unchanged accepted',lambda:v.preserve_old_items({'items':[{'id':'old','updated_at':'1'}]},[{'id':'old','updated_at':'1'}],[],'en'))
check('generic11 and direct20 kept separate',lambda:v.generic_maker_scope(b,b['generic_manufacturer_listing']+[{'id':v.MAKER}]))
check('unbound final execution rejected before HTTP',v.verify,True)
with tempfile.TemporaryDirectory() as td:
    from PIL import Image
    root=Path(td);png=root/'native.png';Image.new('RGB',(1536,1024),'#F3EAD8').save(png)
    sha=v.digest(png.read_bytes());proof=root/'proof.json';obj={'media':[{'id':p['source_media_id'],'catalogue_item_id':p['source_item_id'],'sha256':sha}]}
    proof.write_text(json.dumps(obj));np={**p,'source_original_sha256':sha,'upload_path':str(png)}
    trace={'source_item_id':p['source_item_id'],'source_media_id':p['source_media_id'],
           'canonical_native':{'path':str(png),'sha256':sha},'historical_metadata_evidence':[{'file':str(proof),
             'file_sha256':v.digest(proof.read_bytes()),'pointer':'/media/0','fields':obj['media'][0]}]}
    check('synthetic native PNG+historical pointer accepted',lambda:v.native_original_scope([np],[trace]))
    check('changed native SHA rejected',lambda:v.native_original_scope([modified(np,['source_original_sha256'],'b'*64)],[trace]),True)
receipt={'status':'PASS_OFFLINE_FRAMEWORK_ONLY','tests_passed':len(results),'tests':results,
 'framework_sha256':v.digest((W/'verify_public_result.py').read_bytes()),'test_code_sha256':v.digest(Path(__file__).read_bytes()),
 'fixture_proposed_field_sha256':v.digest((W/'publication-field-proposal9-v2.json').read_bytes()),
 'scope':'Actual proposed fields plus clearly synthetic UUID/Owner/media/native fixtures. No final actual binding, no full HTTP capture implemented.',
 'final_actual_inputs_bound':False,'HTTP_requests':0,'production_mutations':False}
(W/'verifier-framework-offline-guards.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:receipt[k] for k in ('status','tests_passed','framework_sha256','test_code_sha256','final_actual_inputs_bound')}))
