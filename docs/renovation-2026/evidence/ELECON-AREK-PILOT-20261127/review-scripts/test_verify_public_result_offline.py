#!/usr/bin/env python3
"""Bounded offline guards. No HTTP; fixtures never represent production evidence."""
import importlib.util,json,hashlib,uuid
from pathlib import Path
from copy import deepcopy
W=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('elecon_verifier',W/'verify_public_result.py')
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
net_calls=[]
def forbidden(*a,**k):
    net_calls.append(True);raise AssertionError('HTTP forbidden in offline guard tests')
v.fetch_bytes=forbidden
results=[]
def check(name,fn,rejected=False):
    try:fn()
    except (v.VerificationFailure,KeyError,ValueError) as e:
        if not rejected:raise
        results.append({'name':name,'status':'PASS_REJECTED','error_type':type(e).__name__});return
    if rejected:raise AssertionError(name+' unexpectedly accepted')
    results.append({'name':name,'status':'PASS_ACCEPTED'})
def read(n):
    p=W/n;return json.loads(p.read_bytes()),v.digest(p.read_bytes())
docs={n:read(n) for n in v.SEALED_BATCHES}
adoption=read(v.SCOPE_ADOPTION_FILENAME);effective=read('publication-plan.json')
expected,batches=v.source_fields(docs)
assert len(expected)==62
actual=read('production-mutation-ledger.json')[0]
pairs={r['candidate_id']:r['existing_uuid'] for r in effective[0]['items'] if r['existing_uuid']}
pairs.update(dict(read('production-browser-receipts-batch02.json')[0]['created_and_published_uuid_pairs']))
pairs.update({r['candidate_id']:r['id'] for r in actual['new_items']})
for c in expected:pairs.setdefault(c,str(uuid.uuid5(uuid.NAMESPACE_URL,'offline-fixture-only:'+c)))
fixture=deepcopy(actual)
fixture.update(publication_scope_sealed=True,state='ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION',approved_item_count=62,
    new_items=[{'candidate_id':c,'comparison_code_key':c,'id':pairs[c],'state':'published','batch':batches[c]} for c in expected])
def scope(l=fixture,d=docs,a=adoption,e=effective):return v.catalogue_scope(l,d,a,e)
bound=v.FINAL_INPUTS_BOUND
v.FINAL_INPUTS_BOUND=False
check('unbound_final_gate_refuses_before_HTTP',v.guard_final_inputs,True)
v.FINAL_INPUTS_BOUND=bound
check('actual_three_immutable_source_batches_exact62',lambda:v.source_fields(docs))
check('effective62_scope_complete_fixture_accepts',scope)
partial_actual=deepcopy(actual)
partial_actual.update(publication_scope_sealed=False,new_items=actual['new_items'][:11])
check('partial_real_ledger_fixture_rejects',lambda:scope(l=partial_actual),True)
d=deepcopy(docs);d.pop(next(iter(d)));check('omitted_source_batch_rejects',lambda:v.source_fields(d),True)
d=deepcopy(docs);n=next(iter(d));d[n]=(d[n][0],'0'*64);check('wrong_source_hash_rejects',lambda:v.source_fields(d),True)
d=deepcopy(docs);d[n][0]['items'][0]['proposed_action']='UPDATE';check('unknown_source_action_rejects',lambda:v.source_fields(d),True)
d=deepcopy(docs);d[n][0]['items'][0]['catalogue_fields']['article_number']='invented';check('invented_factory_article_rejects',lambda:v.source_fields(d),True)
d=deepcopy(docs);d[n][0]['items'][0]['catalogue_fields']['colour_name']='invented';check('unapproved_public_colour_rejects',lambda:v.source_fields(d),True)
l=deepcopy(fixture);l['new_items'].pop();check('partial_final_fixture_rejects',lambda:scope(l=l),True)
l=deepcopy(fixture);l['new_items'][1]['id']=l['new_items'][0]['id'];check('duplicate_actual_UUID_rejects',lambda:scope(l=l),True)
l=deepcopy(fixture);c=next(c for c in expected if batches[c]==1);next(r for r in l['new_items'] if r['candidate_id']==c)['id']=str(uuid.uuid4());check('changed_first11_UUID_rejects',lambda:scope(l=l),True)
l=deepcopy(fixture);l['new_items'][0]['state']='draft';check('unpublished_actual_target_rejects',lambda:scope(l=l),True)
e=deepcopy(effective);e[0]['items'][0]['catalogue_fields']['display_name_en']+=' changed';check('changed_effective_field_rejects',lambda:scope(e=e),True)
check('wrong_effective_source_hash_rejects',lambda:scope(e=(effective[0],'0'*64)),True)
a=deepcopy(adoption);a[0]['merged_unpublished_proposals'].pop(next(iter(a[0]['merged_unpublished_proposals'])));check('missing_exact_root_merge_rejects',lambda:scope(a=a),True)
a=deepcopy(adoption);a[0]['narrowed_public_fields'][0]['changed_fields']['prototype_model']['after']='unapproved';check('wrong_root_narrowing_rejects',lambda:scope(a=a),True)
plan=read('media-upload-plan-batch-01.json')[0]
media_fixture=deepcopy(actual)
media_fixture['media']={r['candidate_id']:deepcopy(actual['media'][r['candidate_id']]) for r in plan['rows']}
media_fixture['approved_media_plan']={'path':'media-upload-plan-batch-01.json','sha256':read('media-upload-plan-batch-01.json')[1],'target_count':1,'unique_original_sha_count':1}
check('actual_first_native_media_schema_and_bytes_accepts',lambda:v.media_scope(media_fixture,expected,pairs,plan))
l=deepcopy(media_fixture);l['media']={};check('partial_nonzero_registration_never_becomes_zero',lambda:v.media_scope(l,expected,pairs,plan),True)
p=deepcopy(plan);p['target_candidates']=2;check('wrong_target_candidates_count_rejects',lambda:v.media_scope(media_fixture,expected,pairs,p),True)
p=deepcopy(plan);p['rows'][0]['article_number']='invented';check('invented_media_factory_article_rejects',lambda:v.media_scope(media_fixture,expected,pairs,p),True)
p=deepcopy(plan);p['rows'][0]['target_actual_uuid']=str(uuid.uuid4());check('wrong_target_media_UUID_rejects',lambda:v.media_scope(media_fixture,expected,pairs,p),True)
p=deepcopy(plan);p['rows'][0]['source_original_sha256']='0'*64;check('wrong_native_SHA_rejects',lambda:v.media_scope(media_fixture,expected,pairs,p),True)
l=deepcopy(media_fixture);l['approved_media_plan']={'path':None,'sha256':None,'target_count':0,'unique_original_sha_count':0};l['media']={};check('explicit_zero_image_fixture_accepts',lambda:v.media_scope(l,expected,pairs,None))
l=deepcopy(media_fixture);l['approved_media_plan']={'path':None,'sha256':None,'target_count':0,'unique_original_sha_count':0};check('zero_claim_with_live_registration_rejects',lambda:v.media_scope(l,expected,pairs,None),True)
check('authoritative_top_level_count62_nested_default0_accepts',lambda:v.authoritative_maker_count({'item_count':62,'series':[],'manufacturer':{'item_count':0}},62))
check('wrong_authoritative_top_level61_rejects',lambda:v.authoritative_maker_count({'item_count':61,'series':[],'manufacturer':{'item_count':62}},62),True)
check('original_source8members7checksums_names4_preserved',v.source_preservation)
check('own_logo_source_exact_processor_reproduction_bound',lambda:v.logo_scope(actual))
check('actual_new_maker_owner_witness_accepts',lambda:v.manufacturer_creation(actual))
if (W/'media-upload-plan.json').exists():
    final_plan=read('media-upload-plan.json')[0]
    check('actual_root_five_native_scope_exact_plan_accepts',lambda:v.media_adoption_scope(final_plan))
    p=deepcopy(final_plan);p['rows'][0]['target_actual_uuid']=str(uuid.uuid4())
    check('changed_final_root_media_target_rejects',lambda:v.media_adoption_scope(p),True)
if v.FINAL_OWNER_SHA256 and (W/v.FINAL_OWNER_FILENAME).exists():
    owner_fixture=deepcopy(actual)
    owner_fixture['owner_field_readbacks']=[{'path':v.FINAL_OWNER_FILENAME,'sha256':v.FINAL_OWNER_SHA256}]
    owner_doc={v.FINAL_OWNER_FILENAME:read(v.FINAL_OWNER_FILENAME)}
    check('actual_Owner62_exact19_fields_hash_accepts',lambda:v.owner_field_witnesses(owner_fixture,pairs,owner_doc,expected))
    d=deepcopy(owner_doc);d[v.FINAL_OWNER_FILENAME][0]['actual_owner_projection_sha256']='0'*64
    check('changed_actual_Owner62_projection_rejects',lambda:v.owner_field_witnesses(owner_fixture,pairs,d,expected),True)
if bound:
    check('actual_final62_scope_accepts_without_fixtures',lambda:scope(l=actual))
    check('all_actual_frozen_local_inputs_Owner62_and_final_native_media_accept',v.local_inputs)
assert not net_calls
receipt={'schema':'ELECON_OFFLINE_VERIFIER_GUARDS_V1','status':'PASS','script_sha256':v.digest((W/'verify_public_result.py').read_bytes()),'tests_passed':len(results),'tests':results,'source_scope_actual_immutable_rows':62,'actual_first_native_media_test_count':1,'final_media5_and_full_Owner_ledger_not_yet_bound':not bound,'synthetic_complete_scope_fixture_explicitly_not_production_proof':True,'network_calls':0,'production_mutations':False}
out=W/'verifier-offline-guards.json';out.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'status':'PASS','tests':len(results),'script_sha256':receipt['script_sha256'],'receipt_sha256':v.digest(out.read_bytes()),'network_calls':0}))
