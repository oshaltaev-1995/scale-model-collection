#!/usr/bin/env python3
"""Offline SSM guards. Synthetic completion fixtures never assert production state."""
from copy import deepcopy
import hashlib,importlib.util,json,pathlib,sys,uuid
from datetime import datetime,timezone
W=pathlib.Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('ssm_verify',W/'verify_public_result.py')
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
network_calls=[]
def forbid(*a,**k):
 network_calls.append(True);raise AssertionError('OFFLINE_NETWORK_FORBIDDEN')
v.fetch_bytes=forbid
cases=[]
def check(name,fn,reject=False):
 try:
  result=fn()
 except v.VerificationFailure:
  if not reject:raise
  cases.append({'case':name,'status':'PASS_REJECTED'})
 else:
  if reject:raise AssertionError('Guard accepted invalid fixture: '+name)
  cases.append({'case':name,'status':'PASS_ACCEPTED'})
  return result
D={n:v.read_json(n) for n in v.SEALED_BATCHES}
A=v.read_json('root-canonical-name-amendment.json');S=v.read_json('publication-scope-adoption.json')
expected,batches=check('actual20_sealed_plans_524_exact_five_name_amendments',lambda:v.approved_fields(D,A,S))
assert len(expected)==524
for c in A[0]['changes']:
 assert expected[c['candidate_id']]['catalogue_fields']['name']==c['new_value']
# Explicitly verify all untouched fields against each original, not implementation mirrors.
original={r['candidate_id']:r for doc,_ in D.values() for r in doc['items']}
changed={c['candidate_id'] for c in A[0]['changes']}
assert {c for c in expected if original[c]!=expected[c]}==changed
assert all({k:x for k,x in original[c]['catalogue_fields'].items() if k!='name'}=={k:x for k,x in expected[c]['catalogue_fields'].items() if k!='name'} for c in expected)
cases.append({'case':'actual_raw524_preserved_except_exact_five_name_slots','status':'PASS_ACCEPTED'})
check('wrong_amendment_hash',lambda:v.approved_fields(D,(A[0],'0'*64),S),True)
bad=deepcopy(A[0]);bad['changes'][0]['field']='prototype_model'
check('unknown_amendment_field',lambda:v.approved_fields(D,(bad,A[1]),S),True)
bad=deepcopy(A[0]);bad['changes'][0]['new_value']='invented body'
check('amendment_wrong_name_derivation',lambda:v.approved_fields(D,(bad,A[1]),S),True)
bad=deepcopy(D);n=next(iter(bad));bad[n][0]['items'][0]['proposed_action']='UPDATE'
check('unknown_update_action',lambda:v.approved_fields(bad,A,S),True)
bad=dict(D);n=next(iter(bad));bad[n]=(bad[n][0],'0'*64)
check('original_plan_hash_changed',lambda:v.approved_fields(bad,A,S),True)
real,real_sha=v.read_json('production-mutation-ledger.json')
real_count=len(real['new_items'])
if real.get('publication_scope_sealed') is not True:
 check('actual_partial_unsealed_root_ledger_refused',lambda:v.catalogue_scope(real,D,A,S),True)
else:
 check('actual_complete_root_scope',lambda:v.catalogue_scope(real,D,A,S))
fixture=deepcopy(real);fixture['state']='ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION';fixture['publication_scope_sealed']=True
known={r['candidate_id']:r for r in real['new_items']}
fixture['new_items']=[known.get(c,{'candidate_id':c,'comparison_code_key':c,'id':str(uuid.uuid5(uuid.NAMESPACE_URL,'SSM_OFFLINE_NONPRODUCTION_FIXTURE/'+c)),'batch':batches[c],'state':'published'}) for c in expected]
fixture['approved_item_count']=524
ex,mapping=check('synthetic_complete524_fixture_not_production_claim',lambda:v.catalogue_scope(fixture,D,A,S))
bad=deepcopy(fixture);bad['new_items'].pop()
check('partial523_cannot_pass_as524',lambda:v.catalogue_scope(bad,D,A,S),True)
bad=deepcopy(fixture);bad['new_items'][-1]['id']=bad['new_items'][0]['id']
check('duplicate_actual_uuid',lambda:v.catalogue_scope(bad,D,A,S),True)
bad=deepcopy(fixture);bad['new_items'][0]['state']='draft'
check('one_unpublished_card_refused',lambda:v.catalogue_scope(bad,D,A,S),True)
plan,plan_sha=v.read_json('media-upload-plan.json');assert plan_sha==v.FINAL_MEDIA_PLAN_SHA256
fixture['approved_media_plan']={'path':'media-upload-plan.json','sha256':plan_sha,'target_count':3,'unique_original_sha_count':2}
fixture['media']={}
for row in plan['rows']:
 c=row['article_as_source'];assert mapping[c]==row['target_actual_uuid']
 fixture['media'][c]={'article':c,'target_item_id':mapping[c],'media_id':str(uuid.uuid5(uuid.NAMESPACE_URL,'SSM_OFFLINE_SYNTHETIC_MEDIA/'+c)),
  'state':'published','source_item_id':row['source_item_id'],'source_media_id':row['source_media_id'],
  'source_original_sha256':row['source_original_sha256'],'original_sha256':row['source_original_sha256'],
  'actual_owner_original_sha_witness':True}
media,natives=check('sealed_three_media_two_actual_native_hashes_with_synthetic_registration_fixture',lambda:v.media_scope(fixture,ex,mapping,plan))
assert len(media)==3 and len(natives)==2
bad=deepcopy(fixture);bad['media'].pop(next(iter(bad['media'])))
check('partial_two_of_three_media_refused',lambda:v.media_scope(bad,ex,mapping,plan),True)
bad=deepcopy(fixture);bad['media'][next(iter(bad['media']))]['original_sha256']='0'*64
check('actual_owner_original_sha_mismatch',lambda:v.media_scope(bad,ex,mapping,plan),True)
bad=deepcopy(fixture);bad['media'][next(iter(bad['media']))]['actual_owner_original_sha_witness']=False
check('missing_actual_owner_original_sha_witness',lambda:v.media_scope(bad,ex,mapping,plan),True)
bad=deepcopy(fixture);bad['media'][next(iter(bad['media']))]['target_item_id']=str(uuid.uuid4())
check('wrong_registered_target_uuid',lambda:v.media_scope(bad,ex,mapping,plan),True)
check('actual_source_and_names_archives_18_plus4_declared_checksums',v.source_preservation)
check('actual_native_logo_and_independent_processor_proof',lambda:v.logo_scope(real))
check('actual_top_level_maker524_nested_default0',lambda:v.authoritative_maker_count({'item_count':524,'series':[],'manufacturer':{'item_count':0}},524))
check('wrong_top_level_maker523',lambda:v.authoritative_maker_count({'item_count':523,'series':[],'manufacturer':{'item_count':524}},524),True)
# Exact19-field Owner fixture proves hash implementation and rejects omission/tampering.
old_owner=v.FINAL_OWNER_SHA256;v.FINAL_OWNER_SHA256='f'*64
fixture['owner_field_readbacks']=[{'path':v.FINAL_OWNER_FILENAME,'sha256':v.FINAL_OWNER_SHA256}]
ids=sorted(mapping.values());inv={item:c for c,item in mapping.items()}
vectors=[]
for item in ids:
 values={**ex[inv[item]]['catalogue_fields'],'display_order':0,'editorial_state':'published'}
 vectors.append([item,*[values[k] for k in v.OWNER_FIELDS]])
h=hashlib.sha256(json.dumps(vectors,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
owner={'actual_browser_authenticated_GET':True,'mismatches':[],'exact_fields_checked':524,'checked_fields':list(v.OWNER_FIELDS),'UUIDs':ids,
 'actual_owner_projection_sha256':h,'expected_exact_sealed_plan_projection_sha256':h,
 'source_plan_sha256':{n:r['sha256'] for n,r in v.SEALED_BATCHES.items()},'canonical_name_amendment_sha256':v.NAME_AMENDMENT_SHA256}
check('synthetic_complete_owner524_projection_recomputed_from_effective_plans',lambda:v.owner_field_witnesses(fixture,mapping,{v.FINAL_OWNER_FILENAME:(owner,v.FINAL_OWNER_SHA256)},ex))
bad=deepcopy(owner);bad['actual_owner_projection_sha256']='0'*64
check('wrong_actual_owner_projection_hash',lambda:v.owner_field_witnesses(fixture,mapping,{v.FINAL_OWNER_FILENAME:(bad,v.FINAL_OWNER_SHA256)},ex),True)
bad=deepcopy(owner);bad['checked_fields'].remove('description_en')
check('owner_omits_english_description',lambda:v.owner_field_witnesses(fixture,mapping,{v.FINAL_OWNER_FILENAME:(bad,v.FINAL_OWNER_SHA256)},ex),True)
v.FINAL_OWNER_SHA256=old_owner
if not v.FINAL_INPUTS_BOUND:
 check('unbound_framework_network_gate_refused',v.guard_final_inputs,True)
else:
 check('bound_final_input_pins_present',v.guard_final_inputs)
 actual_inputs=check('actual_frozen524_ledger_owner19_media3_native2_sources22_and_logo_complete_local_preflight',v.local_inputs)
 assert len(actual_inputs[2])==524 and len(actual_inputs[4])==3 and len(actual_inputs[5])==2
 old_bound=v.FINAL_INPUTS_BOUND;v.FINAL_INPUTS_BOUND=False
 check('final_gate_false_still_refuses_before_http',v.guard_final_inputs,True)
 v.FINAL_INPUTS_BOUND=old_bound
assert network_calls==[]
receipt={'schema':'SSM_VERIFIER_OFFLINE_GUARDS_V1','status':'PASS','at_utc':datetime.now(timezone.utc).isoformat(),
 'script_sha256':hashlib.sha256((W/'verify_public_result.py').read_bytes()).hexdigest(),
 'cases_passed':len(cases),'cases':cases,'network_calls':0,'production_mutations':False,
 'actual20plan_scope':524,'actual_name_changes_only':5,'actual_root_ledger_count_when_tested':real_count,
 'actual_root_ledger_sha256_when_tested':real_sha,'FINAL_INPUTS_BOUND':v.FINAL_INPUTS_BOUND,
 'synthetic_complete_scope_and_owner_media_fixtures_are_not_production_claims':True,
 'actual_retained_native_png_hashes_recomputed':len(natives),'actual_source_declared_checksums':18,'actual_names_declared_checksums':4}
output=W/(sys.argv[1] if len(sys.argv)>1 else 'verifier-offline-guards.json')
assert output.parent==W and not output.exists()
output.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'status':'PASS','cases':len(cases),'script_sha256':receipt['script_sha256'],'receipt':str(output),'receipt_sha256':hashlib.sha256(output.read_bytes()).hexdigest(),'actual_root_count':real_count,'network_calls':0}))
