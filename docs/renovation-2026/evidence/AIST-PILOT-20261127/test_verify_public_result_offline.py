#!/usr/bin/env python3
"""AIST bounded offline guards: exact real188/11 inputs, adversarial copies only."""
import importlib.util,json,hashlib
from pathlib import Path
from copy import deepcopy
from contextlib import contextmanager
W=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('aist_verifier',W/'verify_public_result.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
network_calls=[]
def no_network(*a,**kw):network_calls.append(1);raise AssertionError('NO_NETWORK_PERMITTED_IN_OFFLINE_GUARDS')
m.urlopen=no_network
original_gate=m.FINAL_INPUTS_BOUND;original_review=m.FINAL_ADAPTERS_REVIEWED
results=[]
def run(name,fn,reject=False):
 try:fn()
 except m.VerificationFailure:
  if not reject:raise
 else:
  if reject:raise AssertionError('Expected fail-closed rejection: '+name)
 results.append({'name':name,'status':'PASS'})
@contextmanager
def changed(obj,key,value):
 old=getattr(obj,key);setattr(obj,key,value)
 try:yield
 finally:setattr(obj,key,old)
def failgate():
 with changed(m,'FINAL_INPUTS_BOUND',False):m.guard_final_inputs()
run('unbound_refuses_before_HTTP',failgate,True)
m.FINAL_INPUTS_BOUND=m.FINAL_ADAPTERS_REVIEWED=True
x=m.local_inputs();ledger,base,expected,mapping,media,natives,owner,source,logo,hashes=x
run('actual188_11_native11_immutable_inputs_accepted',lambda:m.require(len(expected)==188 and len(media)==len(natives)==11,'Actual count mismatch'))
docs={n:m.read_json(n) for n in m.SEALED_BATCHES};adoption=m.read_json(m.SCOPE_ADOPTION_FILENAME);effective=m.read_json(m.EFFECTIVE_PLAN_FILENAME)
def scope(mutator):
 l=deepcopy(ledger);mutator(l);return m.catalogue_scope(l,docs,adoption,effective)
run('partial187_actual_cards_rejected',lambda:scope(lambda l:l['new_items'].pop()),True)
run('duplicate_actual_UUID_rejected',lambda:scope(lambda l:l['new_items'][1].update(id=l['new_items'][0]['id'])),True)
run('draft_instead_published_rejected',lambda:scope(lambda l:l['new_items'][0].update(state='draft')),True)
run('wrong_actual_candidate_rejected',lambda:scope(lambda l:l['new_items'][0].update(candidate_id='UNAPPROVED')),True)
run('generation_calls_rejected',lambda:scope(lambda l:l.update(generation_calls=1)),True)
run('wrong_final_scope_ref_rejected',lambda:scope(lambda l:l['full_publication_plan'].update(sha256='0'*64)),True)
run('unsealed_scope_rejected',lambda:scope(lambda l:l.update(publication_scope_sealed=False)),True)
def bad_source(kind):
 ds=deepcopy(docs);name='publication-plan-batch-03-v2.json'
 if kind=='sha':ds[name]=(ds[name][0],'0'*64)
 elif kind=='old03':ds['publication-plan-batch-03.json']=ds.pop(name)
 elif kind=='field':ds[name][0]['items'][0]['catalogue_fields']['article_number']='INVENTED'
 elif kind=='action':ds[name][0]['items'][0]['proposed_action']='UPDATE'
 elif kind=='duplicate':ds[name][0]['items'][1]['candidate_id']=ds[name][0]['items'][0]['candidate_id']
 return m.source_fields(ds)
for k in ['sha','old03','field','action','duplicate']:run('source_'+k+'_rejected',lambda k=k:bad_source(k),True)
def changed_effective():
 p,s=deepcopy(effective);p['items'][0]['catalogue_fields']['display_name_ru']='Wrong'
 return m.catalogue_scope(ledger,docs,adoption,(p,s))
run('full188_field_mismatch_rejected',changed_effective,True)
def held_extra():
 e=deepcopy(expected);cross=m.read_json('source240-identity-crosswalk.json')[0];c=next(r['source_candidate_id'] for r in cross['rows'] if r['target_candidate_id'] is None);e[c]=deepcopy(next(iter(e.values())))
 return m.source_crosswalk(e)
run('held_original_candidate_never_created',held_extra,True)
def owner_bad(kind):
 d,s=m.read_json(m.FINAL_OWNER_FILENAME);d=deepcopy(d)
 if kind=='hash':d['actual_owner_projection_sha256']='0'*64
 if kind=='coverage':d['UUIDs'].pop()
 if kind=='field':d['checked_fields'].remove('description_ru')
 return m.owner_field_witnesses(ledger,mapping,{m.FINAL_OWNER_FILENAME:(d,s)},expected)
for k in ['hash','coverage','field']:run('Owner_'+k+'_rejected',lambda k=k:owner_bad(k),True)
plan=m.read_json(m.FINAL_MEDIA_PLAN_FILENAME)[0]
def media_bad(kind):
 l,p=deepcopy(ledger),deepcopy(plan);c=next(iter(l['media']))
 if kind=='partial':l['media'].pop(c)
 elif kind=='extra':l['media']['UNAPPROVED']=deepcopy(l['media'][c])
 elif kind=='original':l['media'][c]['original_sha256']='0'*64
 elif kind=='target':l['media'][c]['target_item_id']='00000000-0000-0000-0000-000000000000'
 elif kind=='witness':l['media'][c]['actual_owner_original_sha_witness']=False
 elif kind=='classification':p['items'][0]['prototype_granularity']='exact_modification'
 elif kind=='generation':p['items'][0]['new_generation_allowed']=True
 elif kind=='native':p['items'][0]['native']['dimensions']=[1000,667]
 return m.media_scope(l,expected,mapping,p,base)
for k in ['partial','extra','original','target','witness','classification','generation','native']:run('media_'+k+'_rejected',lambda k=k:media_bad(k),True)
run('nested_maker_DTO_count_zero_allowed',lambda:m.authoritative_maker_count({'item_count':188,'series':[],'manufacturer':{'item_count':0}},188))
run('wrong_top_level_maker_count_rejected',lambda:m.authoritative_maker_count({'item_count':187,'series':[],'manufacturer':{'item_count':188}},188),True)
projections={r['id']:r for r in base['items']};newids=set(mapping.values());combined={**projections,**{i:{'id':i} for i in newids}}
run('old2371_stable_projection_accepted',lambda:m.old_preservation(base,combined,newids,'en'))
def changed_old():
 current=deepcopy(combined);next(iter(current.values()))['updated_at']='ALTERED';return m.old_preservation(base,current,newids,'en')
run('old_timestamp_change_rejected',changed_old,True)
def lost_old():
 current=deepcopy(combined);current.pop(next(iter(projections)));return m.old_preservation(base,current,newids,'en')
run('missing_old_UUID_rejected',lost_old,True)
# Transport must reject non-HTTPS before urlopen.
run('plaintext_transport_rejected',lambda:m.fetch_bytes('http://example.invalid',label='offline'),True)
# Reach the entire terminal verify() path with mocked public GET/image bodies.
# Local native/source/Owner proofs remain ACTUAL. No mock PASS is a live receipt.
def full_mock_end_verification():
    def dto(projection):
        d={k:deepcopy(v) for k,v in projection.items() if k not in ('manufacturer_id','manufacturer_name')}
        d['manufacturer']={'id':projection['manufacturer_id'],'name':projection['manufacturer_name']}
        if d['primary_image']:
            d['primary_image']={**d['primary_image'],'url':'https://example.invalid/mock-gallery'}
        return d
    live={loc:{r['id']:dto(r) for r in base['items_ru' if loc=='ru' else 'items']} for loc in m.LOCALES}
    for loc in m.LOCALES:
        for c,r in expected.items():
            f=r['catalogue_fields'];uid=mapping[c]
            row={k:deepcopy(f[k]) for k in ('article_number','issue_number','prototype_model','prototype_production_years','colour_name','release_date','aliases')}
            row.update(id=uid,name=f['display_name_'+loc],manufacturer={'id':m.AIST,'name':ledger['manufacturer']['display_name_'+loc]},
                brand=next((deepcopy(x) for x in base['brands'] if x['id']==f['brand_id']),None),
                scale=next(deepcopy(x) for x in base['scales'] if x['id']==f['scale_id']),series=None,
                merged_into_id=None,merged_at=None,created_at='2026-11-27T15:00:00Z',updated_at='2026-11-27T15:00:00Z',primary_image=None)
            if c in media:row['primary_image']={'media_id':media[c]['media_id'],'media_type':'image/webp','width':960,'height':640,
                'view_type':'main','content_kind':'prototype_illustration','prototype_granularity':'base_vehicle','alt_text':None,
                'attribution_required':False,'public_attribution':None,'url':'https://example.invalid/mock-gallery'}
            live[loc][uid]=row
    oldmakers={(r['locale'],r['manufacturer']['id']):r for r in base['manufacturer_details_ru_en']}
    def fake_paged(path,locale='en',params=None):
        if path=='/items':rows=list(live[locale].values())
        elif path=='/manufacturers':rows=[*deepcopy(base['generic_manufacturer_listing']),{'id':m.AIST}]
        elif path=='/brands':rows=deepcopy(base['brands'])
        elif path=='/scales':rows=deepcopy(base['scales'])
        else:raise AssertionError('Unexpected mocked paged route '+path)
        return rows,[{'offline_mock':True,'api_path':path}]
    def fake_get(path,locale='en',params=None):
        if path.startswith('/items/'):
            row=deepcopy(live[locale][path.rsplit('/',1)[1]])
            if row['primary_image']:row['primary_image'].update(width=1536,height=1024,url='https://example.invalid/mock-detail')
            return row,{'offline_mock':True,'api_path':path}
        if path=='/items':
            q=params['q'];rows=[deepcopy(r) for r in live[locale].values() if r['manufacturer']['id']==m.AIST and r['name']==q]
            return {'items':rows,'total':len(rows),'page':1,'page_size':100},{'offline_mock':True,'api_path':path}
        if path.startswith('/manufacturers/'):
            mid=path.rsplit('/',1)[1]
            if mid!=m.AIST:
                old=oldmakers[(locale,mid)];man=deepcopy(old['manufacturer']);man['logo_url']='https://example.invalid/oldlogo' if man['public_logo_present'] else None
                return {'manufacturer':man,'item_count':old['item_count']},{'offline_mock':True,'api_path':path}
            man={'id':mid,'name':ledger['manufacturer']['display_name_'+locale],
                 'display_name':ledger['manufacturer']['display_name_'+locale],
                 'description':ledger['manufacturer']['description_'+locale],
                 'created_at':'2026-11-27T14:00:00Z','updated_at':'2026-11-27T14:01:00Z','logo_source_url':None,'logo_attribution':None,
                 'item_count':0,'series_count':0,'is_catalogue_placeholder':False,'logo_url':'https://example.invalid/mock-logo'}
            return {'manufacturer':man,'item_count':188,'series':[]},{'offline_mock':True,'api_path':path}
        raise AssertionError('Unexpected mocked GET route '+path)
    def fake_image(url,label,expected_dimensions=None,require_transparency=False):
        return {'offline_mock':True,'decoded':True,'dimensions':list(expected_dimensions),'no_exif':True,'no_xmp':True,
                'sha256':m.LOGO_BODY_SHA256 if require_transparency else '1'*64,'bytes':49950 if require_transparency else 1000}
    original_source=m.source_preservation;calls=[]
    def source_checked():calls.append(1);return original_source()
    with changed(m,'paged',fake_paged),changed(m,'get_json',fake_get),changed(m,'inspect_image',fake_image),changed(m,'source_preservation',source_checked):
        result=m.verify()
    m.require(result['status']=='PASS_PUBLIC_SCOPE' and result['verified_published_items']==188
        and result['new_illustrated_items']==11 and result['new_unillustrated_items']==177
        and result['global_public_census']['total']==2559 and result['global_public_census']['primary_media_reference_count']==1351
        and result['known_manufacturer_checks']['count']==18 and len(calls)==2
        and result['verification_code_sha256']==m.digest((W/'verify_public_result.py').read_bytes()),
        'Mocked full verifier did not reach terminal source+code preservation checks')
run('positive_full_verify_reaches_end_source_and_code_preservation',full_mock_end_verification)

assert network_calls==[],network_calls
m.FINAL_INPUTS_BOUND=original_gate;m.FINAL_ADAPTERS_REVIEWED=original_review
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
local={'schema':'AIST_FINAL_LOCAL_INPUTS_OFFLINE_VERIFICATION_V1','status':'PASS_ACTUAL188_11_11_OFFLINE_INPUTS',
 'network_requests':0,'temporary_gate_override_only_inside_offline_test':not original_gate,
 'final_actual_inputs_bound':bool(original_gate and original_review),'verifier_sha256':sha(W/'verify_public_result.py'),
 'frozen_ledger_sha256':m.LEDGER_SHA256,'approved_items':188,'actual_published_media_bindings':11,
 'distinct_native_originals':11,'expected_new_gaps':177,'actual_owner_19_field_hash':owner['owner_projection_sha256_independently_recomputed'],
 'source_preservation':source,'native_master_checks':natives,'input_sha256':hashes,'production_mutations':False,'generation_calls':0}
(W/'final-local-inputs-verification.json').write_text(json.dumps(local,ensure_ascii=False,indent=2)+'\n')
receipt={'schema':'AIST_VERIFIER_OFFLINE_GUARDS_V1','status':'PASS','tests':results,'tests_passed':len(results),
 'test_count':len(results),'verifier_sha256':sha(W/'verify_public_result.py'),'test_helper_sha256':sha(Path(__file__)),
 'final_actual_inputs_bound':bool(original_gate and original_review),'actual_complete_inputs_checked':True,
 'actual188_11_11':True,'network_requests':0,'production_mutations':False,
 'local_inputs_receipt_sha256':sha(W/'final-local-inputs-verification.json')}
(W/'verifier-offline-guards.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'status':'PASS','tests_passed':len(results),'verifier_sha256':receipt['verifier_sha256'],
 'test_helper_sha256':receipt['test_helper_sha256'],'guards_sha256':sha(W/'verifier-offline-guards.json'),
 'local_inputs_sha256':sha(W/'final-local-inputs-verification.json'),'final_actual_inputs_bound':receipt['final_actual_inputs_bound']}))
