#!/usr/bin/env python3
"""Meaningful offline guards; complete fixtures are explicitly not production proof."""
import importlib.util,json,uuid
from copy import deepcopy
from pathlib import Path
W=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('lomo_verifier',W/'verify_public_result.py');v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
network=[]
def forbidden(*a,**k):network.append(True);raise AssertionError('HTTP forbidden in offline tests')
v.fetch_bytes=forbidden
results=[]
def check(name,fn,reject=False):
    try:fn()
    except (v.VerificationFailure,KeyError,ValueError) as e:
        if not reject:raise
        results.append({'name':name,'status':'PASS_REJECTED','error_type':type(e).__name__});return
    if reject:raise AssertionError(name+' unexpectedly accepted')
    results.append({'name':name,'status':'PASS_ACCEPTED'})
read=v.read_json
docs={n:read(n) for n in v.SEALED_BATCHES};adoption=read(v.SCOPE_ADOPTION_FILENAME);effective=read('publication-plan.json');actual=read('production-mutation-ledger.json')[0]
expected,batches=v.source_fields(docs);assert len(expected)==96
pairs={r['candidate_id']:r['existing_uuid'] for r in effective[0]['items'] if r['existing_uuid']}
pairs.update(dict(read('production-browser-receipts-batch02.json')[0]['created_and_published_uuid_pairs']))
pairs.update({r['candidate_id']:r['id'] for r in actual['new_items']})
synthetic=[]
for c in expected:
    if c not in pairs:pairs[c]=str(uuid.uuid5(uuid.NAMESPACE_URL,'LOMO-OFFLINE-ONLY:'+c));synthetic.append(c)
fixture=deepcopy(actual);fixture.update(publication_scope_sealed=True,state='ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION',approved_item_count=96,
    new_items=[{'candidate_id':c,'comparison_code_key':c,'id':pairs[c],'state':'published','batch':batches[c]} for c in expected])
def scope(l=fixture,d=docs,a=adoption,e=effective):return v.catalogue_scope(l,d,a,e)
bound=v.FINAL_INPUTS_BOUND;v.FINAL_INPUTS_BOUND=False
check('unbound_gate_refuses_before_HTTP',v.guard_final_inputs,True);v.FINAL_INPUTS_BOUND=bound
check('actual_three_immutable_batches_96_fields_accept',lambda:v.source_fields(docs))
check('complete96_scope_fixture_accepts_exact111_crosswalk',scope)
part=deepcopy(actual);part.update(publication_scope_sealed=False,new_items=actual['new_items'][:12]);check('partial_ledger_fixture_rejects',lambda:scope(l=part),True)
d=deepcopy(docs);d.pop(next(iter(d)));check('omitted_batch_rejects',lambda:v.source_fields(d),True)
d=deepcopy(docs);n=next(iter(d));d[n]=(d[n][0],'0'*64);check('wrong_batch_SHA_rejects',lambda:v.source_fields(d),True)
d=deepcopy(docs);d[n][0]['items'][0]['proposed_action']='UPDATE';check('unapproved_update_action_rejects',lambda:v.source_fields(d),True)
d=deepcopy(docs);d[n][0]['items'][0]['catalogue_fields']['prototype_production_years']='1991';check('invented_typed_year_rejects',lambda:v.source_fields(d),True)
l=deepcopy(fixture);l['new_items'].pop();check('partial_final_scope_count_rejects',lambda:scope(l=l),True)
l=deepcopy(fixture);l['new_items'][1]['id']=l['new_items'][0]['id'];check('duplicate_actual_UUID_rejects',lambda:scope(l=l),True)
l=deepcopy(fixture);c=next(c for c in expected if batches[c]==1);next(r for r in l['new_items'] if r['candidate_id']==c)['id']=str(uuid.uuid4());check('changed_first12_UUID_rejects',lambda:scope(l=l),True)
l=deepcopy(fixture);l['new_items'][0]['state']='draft';check('unpublished_target_rejects',lambda:scope(l=l),True)
e=deepcopy(effective);e[0]['items'][0]['catalogue_fields']['display_name_en']+='wrong';check('effective_fields_differ_from_sealed_batches_reject',lambda:scope(e=e),True)
check('wrong_effective_plan_SHA_rejects',lambda:scope(e=(effective[0],'0'*64)),True)
a=deepcopy(adoption);a[0]['colour_source_observation_merges']['LOMO-098']='LOMO-095';check('wrong_root_colour_merge_rejects',lambda:scope(a=a),True)
e=deepcopy(effective);e[0]['source_observation_crosswalk'].pop();check('lost_original_observation_rejects',lambda:scope(e=e),True)
e=deepcopy(effective);e[0]['source_observation_crosswalk'][0]['raw_observation']['code_raw']='invented';check('rewritten_raw_source_code_rejects',lambda:scope(e=e),True)
e=deepcopy(effective);next(r for r in e[0]['source_observation_crosswalk'] if r['source_observation_id']=='LOMO-062')['target_candidate_id']='LOMO-062';check('held_factory_set_silently_created_rejects',lambda:scope(e=e),True)
a=deepcopy(adoption);a[0]['additional_discovered_concrete_release']='OTHER';check('unadopted_live_extra_candidate_rejects',lambda:scope(a=a),True)
d=deepcopy(docs);e=deepcopy(effective)
for n,(doc,_) in d.items():
    for row in doc['items']:
        if row['candidate_id']=='LOMO-105':row['catalogue_fields']['article_number']='LM-097'
next(r for r in e[0]['items'] if r['candidate_id']=='LOMO-105')['catalogue_fields']['article_number']='LM-097'
check('invented_LM_prefix_on_printed097_rejects',lambda:scope(d=d,e=e),True)
d=deepcopy(docs);e=deepcopy(effective)
for n,(doc,_) in d.items():
    for row in doc['items']:
        if row['candidate_id']=='LOMO-097':row['catalogue_fields']['colour_name']='синий'
next(r for r in e[0]['items'] if r['candidate_id']=='LOMO-097')['catalogue_fields']['colour_name']='синий'
check('neutral_colour_anchor_regression_rejects',lambda:scope(d=d,e=e),True)
l=deepcopy(fixture);l['approved_combined_plan']['sha256']='0'*64;check('wrong_root_approved_combined_ref_rejects',lambda:scope(l=l),True)
zero=deepcopy(fixture);zero['media']={};zero['approved_media_plan']={'path':None,'sha256':None,'target_count':0,'unique_original_sha_count':0};check('explicit_zero_media_contract_accepts',lambda:v.media_scope(zero,expected,pairs,None))
z=deepcopy(zero);z['media']={'fake':{}};check('zero_scope_with_registration_rejects',lambda:v.media_scope(z,expected,pairs,None),True)
mp=read('media-upload-plan-batch-01.json')[0];mf=deepcopy(fixture);mf['approved_media_plan']={'path':'media-upload-plan-batch-01.json','sha256':read('media-upload-plan-batch-01.json')[1],'target_count':2,'unique_original_sha_count':1};mf['media']={}
for row in mp['rows']:
    c=row['candidate_id'];mf['media'][c]={'candidate_id':c,'state':'published','target_item_id':row['target_actual_uuid'],'source_item_id':row['source_item_id'],'source_media_id':row['source_media_id'],'source_original_sha256':row['source_original_sha256'],'original_sha256':row['source_original_sha256'],'media_id':str(uuid.uuid5(uuid.NAMESPACE_URL,'OFFLINE-MEDIA:'+c)),'actual_owner_original_sha_witness':True}
check('synthetic2_registrations_actual1_native_PNG_contract_accepts',lambda:v.media_scope(mf,expected,pairs,mp))
l=deepcopy(mf);l['media'].pop(next(iter(l['media'])));check('partial_nonzero_media_never_becomes_zero',lambda:v.media_scope(l,expected,pairs,mp),True)
l=deepcopy(mf);keys=list(l['media']);l['media'][keys[1]]['media_id']=l['media'][keys[0]]['media_id'];check('duplicate_registered_media_UUID_rejects',lambda:v.media_scope(l,expected,pairs,mp),True)
p=deepcopy(mp);p['rows'][0]['target_actual_uuid']=str(uuid.uuid4());check('wrong_registered_target_UUID_rejects',lambda:v.media_scope(mf,expected,pairs,p),True)
l=deepcopy(mf);l['media'][next(iter(l['media']))]['actual_owner_original_sha_witness']=False;check('missing_actual_Owner_original_SHA_witness_rejects',lambda:v.media_scope(l,expected,pairs,mp),True)
check('top_level_maker96_nested_default0_accepts',lambda:v.authoritative_maker_count({'item_count':96,'series':[],'manufacturer':{'item_count':0}},96))
check('wrong_top_level_maker95_rejects',lambda:v.authoritative_maker_count({'item_count':95,'series':[],'manufacturer':{'item_count':96}},96),True)
check('original12members11checksums_names4_preservation',v.source_preservation)
check('own_logo936x613_exact_source_code_proof',lambda:v.logo_scope(actual))
check('actual_new_manufacturer_witness_accepts',lambda:v.manufacturer_creation(actual))
if (W/'media-upload-plan.json').exists():
    final_plan=read('media-upload-plan.json')[0]
    check('actual_root8_adoption_exact_bindings_and_limits_accept',lambda:v.media_adoption_scope(final_plan))
    p=deepcopy(final_plan);p['rows'][0]['target_actual_uuid']=str(uuid.uuid4())
    check('changed_root8_target_UUID_rejects',lambda:v.media_adoption_scope(p),True)
    p=deepcopy(final_plan);p['rows'][0]['scope_limits']=['omitted actual limits']
    check('omitted_base_vehicle_scope_limits_rejects',lambda:v.media_adoption_scope(p),True)
    final_fixture=deepcopy(fixture)
    final_fixture['approved_media_plan']={'path':'media-upload-plan.json','sha256':read('media-upload-plan.json')[1],
                                         'target_count':8,'unique_original_sha_count':5}
    final_fixture['media']={}
    for row in final_plan['rows']:
        c=row['candidate_id']
        final_fixture['media'][c]={'candidate_id':c,'state':'published','target_item_id':row['target_actual_uuid'],
            'source_item_id':row['source_item_id'],'source_media_id':row['source_media_id'],
            'source_original_sha256':row['source_original_sha256'],'original_sha256':row['source_original_sha256'],
            'media_id':str(uuid.uuid5(uuid.NAMESPACE_URL,'OFFLINE-FINAL-MEDIA:'+c)),
            'actual_owner_original_sha_witness':True}
    check('synthetic8_registrations_actual5_native_PNGs_accept',lambda:v.media_scope(final_fixture,expected,pairs,final_plan))
    p=deepcopy(final_plan);p['rows'][0]['content_kind']='miniature_photo'
    check('dishonest_miniature_photo_classification_rejects',lambda:v.media_scope(final_fixture,expected,pairs,p),True)
if v.FINAL_OWNER_SHA256 and (W/v.FINAL_OWNER_FILENAME).exists():
    owner_fixture=deepcopy(actual)
    owner_fixture['owner_field_readbacks']=[{'path':v.FINAL_OWNER_FILENAME,'sha256':v.FINAL_OWNER_SHA256}]
    owner_docs={v.FINAL_OWNER_FILENAME:read(v.FINAL_OWNER_FILENAME)}
    check('actual_Owner96_exact19_field_hash_accepts',lambda:v.owner_field_witnesses(owner_fixture,pairs,owner_docs,expected))
    o=deepcopy(owner_docs);o[v.FINAL_OWNER_FILENAME][0]['actual_owner_projection_sha256']='0'*64
    check('changed_actual_Owner96_hash_rejects',lambda:v.owner_field_witnesses(owner_fixture,pairs,o,expected),True)
if bound:
    check('actual_complete96_scope_accepts_without_fixtures',lambda:scope(l=actual))
    check('all_actual_frozen_local_inputs_accept',v.local_inputs)
assert not network
receipt={'schema':'LOMO_OFFLINE_VERIFIER_GUARDS_V1','status':'PASS','script_sha256':v.digest((W/'verify_public_result.py').read_bytes()),'tests_passed':len(results),'tests':results,'actual_immutable_source_fields':96,'actual_original_source_observations':111,'complete_scope_fixture_synthetic_UUID_count':len(synthetic),'synthetic_media_fixture_not_production_evidence':True,'final_actual_inputs_bound':bound,'network_calls':0,'production_mutations':False};p=W/'verifier-offline-guards.json';p.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n');print(json.dumps({'status':'PASS','tests_passed':len(results),'script_sha256':receipt['script_sha256'],'receipt_sha256':v.digest(p.read_bytes()),'final_actual_inputs_bound':bound,'network_calls':0}))
