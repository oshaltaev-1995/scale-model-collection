#!/usr/bin/env python3
"""Actual sealed schemas plus synthetic completion fixtures; zero HTTP."""
import copy,hashlib,importlib.util,json,uuid
from pathlib import Path
W=Path(__file__).resolve().parent
S=W/'verify_public_result.py'
spec=importlib.util.spec_from_file_location('dip_final_v2',S)
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
net=[]
def forbidden(*a,**k):
 net.append(1);raise AssertionError('Offline guard attemptedHTTP')
v.urlopen=forbidden
checks=[]
def accept(label,fn):
 x=fn();checks.append({'case':label,'expected':'ACCEPT','status':'PASS'});return x
def reject(label,fn):
 try:fn()
 except v.VerificationFailure:checks.append({'case':label,'expected':'REJECT','status':'PASS'})
 else:raise AssertionError(label+': accepted invalidfixture')
bound_flag=v.FINAL_INPUTS_BOUND
v.FINAL_INPUTS_BOUND=False
reject('Unbound final inputs refuse beforeHTTP',v.verify)
v.FINAL_INPUTS_BOUND=bound_flag
source=accept('Actual archive and11declared checksums',v.source_preservation)
docs={n:v.read_json(n) for n in v.SEALED_BATCHES}
amend=v.read_json('publication-scope-amendment.json')
excluded=v.scope_exclusions(docs,amend)
rows=[(n,r) for n,(d,_) in docs.items() for r in d['rows'] if r['candidate_id'] not in excluded]
fixture={'state':'ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION','publication_scope_sealed':True,
'baseline_sha256':v.BASELINE_SHA256,'manufacturer':{'id':v.DIP},'publication_batches':[{'filename':n,**d} for n,d in v.SEALED_BATCHES.items()],
'approved_item_count':len(rows),'generation_calls':0,'code_deployment':False,'direct_database_mutation':False,
'new_items':[{'candidate_id':r['candidate_id'],'comparison_code_key':r['comparison_code_key_not_factory_article'],
'id':str(uuid.uuid5(uuid.NAMESPACE_URL,'NONPRODUCTION-OFFLINE-'+r['candidate_id'])),'state':'published','batch':int(n[-7:-5])} for n,r in rows]}
expected,mapping=accept('Actual sealed plans andexact3ZIM amendment; syntheticcompleteIDs',lambda:v.catalogue_scope(fixture,docs,amend))
live=json.loads((W/'production-mutation-ledger.json').read_text())
partial=copy.deepcopy(fixture);partial['new_items']=live['new_items']
if len(partial['new_items'])<len(rows):reject('Current actual partial ledger cannot pass complete',lambda:v.catalogue_scope(partial,docs,amend))
for label,mutate in [('Missing approved item',lambda d:d['new_items'].pop()),('Wrongcode',lambda d:d['new_items'][0].update(comparison_code_key='wrong')),('Draft target',lambda d:d['new_items'][0].update(state='draft'))]:
 d=copy.deepcopy(fixture);mutate(d);reject(label,lambda d=d:v.catalogue_scope(d,docs,amend))
d=copy.deepcopy(fixture);d['new_items'].append({**d['new_items'][0],'candidate_id':'DIP-101222'})
reject('Announcedonly101222 rejected',lambda:v.catalogue_scope(d,docs,amend))
d=copy.deepcopy(docs);n=next(iter(d));d[n]=(d[n][0],'0'*64)
reject('Changed sealedbatchSHA',lambda:v.catalogue_scope(fixture,d,amend))
reject('Unbound amendmentSHA',lambda:v.catalogue_scope(fixture,docs,(amend[0],'0'*64)))
d=copy.deepcopy(amend[0]);d['affected_batch']['exclude_candidate_ids']=['DIP-101222']
reject('Changed amendmentmembership',lambda:v.catalogue_scope(fixture,docs,(d,amend[1])))
zero={'approved_media_plan':{'path':None,'sha256':None,'target_count':0},'media':{}}
accept('Explicit zeroimage scope',lambda:v.media_scope(zero,expected,mapping,None))
d=copy.deepcopy(zero);d['media']={'extra':{}}
reject('Zeroimage cannot concealmedia',lambda:v.media_scope(d,expected,mapping,None))
o=json.loads((W/'media-upload-plan-batch-01.json').read_text())['rows'][0]
c='DIP-'+o['article_as_source'];approved={**o,'target_actual_uuid':mapping[c]}
plan={'rows':[approved],'target_articles':1,'unique_originals':1,'generation_calls':0,'baseline_sha256':v.BASELINE_SHA256}
a={'article':o['article_as_source'],'target_item_id':mapping[c],'media_id':'SYNTHETIC-NONPRODUCTION-MEDIA','state':'published',
**{k:o[k] for k in ['source_item_id','source_media_id','source_original_sha256']},'original_sha256':o['source_original_sha256'],'actual_owner_original_sha_witness':True}
ml={'approved_media_plan':{'target_count':1,'unique_original_sha_count':1},'media':{o['article_as_source']:a}}
accept('Actual articlekeyed media schema with retained exactnativePNG',lambda:v.media_scope(ml,expected,mapping,plan))
for key,bad in [('target_item_id','wrong'),('original_sha256','0'*64),('actual_owner_original_sha_witness',False),('state','draft')]:
 d=copy.deepcopy(ml);d['media'][o['article_as_source']][key]=bad
 reject('Mediareject '+key,lambda d=d:v.media_scope(d,expected,mapping,plan))
d=copy.deepcopy(ml);d['media']={}
reject('Partialnonzero media scope',lambda:v.media_scope(d,expected,mapping,plan))
d=copy.deepcopy(plan);d['rows'][0]['new_generation_allowed']=True
reject('Newgeneration allowance',lambda:v.media_scope(ml,expected,mapping,d))
owner=json.loads((W/'owner-readback-batches01-to04.json').read_text());owner['UUIDs']=list(mapping.values());owner['exact_fields_checked']=len(mapping)
n='owner-readback-offline-fixture.json';refs=[{'path':n,'sha256':'SYNTHETIC_HASH'}]
accept('Actual Owner receipt schema complete syntheticUUID coverage',lambda:v.owner_field_witnesses({'owner_field_readbacks':refs},mapping,{n:(owner,'SYNTHETIC_HASH')}))
d=copy.deepcopy(owner);d['UUIDs'].pop();d['exact_fields_checked']-=1
reject('Partial Owner fieldcoverage',lambda:v.owner_field_witnesses({'owner_field_readbacks':refs},mapping,{n:(d,'SYNTHETIC_HASH')}))
d=copy.deepcopy(owner);d['checked_fields'].remove('description_en')
reject('Missing actual Englishdescription witness',lambda:v.owner_field_witnesses({'owner_field_readbacks':refs},mapping,{n:(d,'SYNTHETIC_HASH')}))
delegate_name='owner-readback-delegated-batches09-to12.json'
delegate=v.read_json(delegate_name)
delegate_mapping={r['candidate_id']:r['id'] for batch in range(9,13)
 for r in json.loads((W/f'production-browser-receipts-batch{batch:02}.json').read_text())['rows']}
delegate_refs=[{'path':delegate_name,'sha256':delegate[1]}]
delegate_proof=accept('Actual79Owner projection independently recomputed from exactsealedfields andrealcreateUUIDs',
 lambda:v.owner_field_witnesses({'owner_field_readbacks':delegate_refs},delegate_mapping,{delegate_name:delegate},expected))
d=copy.deepcopy(delegate[0]);d['actual_owner_projection_sha256']='0'*64
reject('Wrong actualOwner projectionSHA rejected',
 lambda:v.owner_field_witnesses({'owner_field_readbacks':delegate_refs},delegate_mapping,{delegate_name:(d,delegate[1])},expected))
final_ledger,final_ledger_sha=v.read_json('production-mutation-ledger.json')
accept('Exact finalroot225ledger and identical immutable snapshot',lambda:v.require(
 final_ledger_sha==v.LEDGER_SHA256==v.read_json('production-mutation-ledger-at-final-verification.json')[1],
 'FinalledgerSHA/snapshot differs'))
final_expected,final_mapping=accept('Actual final225publishedUUIDs match15sealedplans and3exclusions',
 lambda:v.catalogue_scope(final_ledger,docs,amend))
final_plan,final_plan_sha=v.read_json('media-upload-plan.json')
accept('Exact sealed final17target7native planSHA',lambda:v.require(
 final_plan_sha==v.FINAL_MEDIA_PLAN_SHA256==final_ledger['approved_media_plan']['sha256'],
 'FinalmediaplanSHA differs'))
final_media,final_native=accept('Actual all17published registrations and7exactretained opaquePNG masters',
 lambda:v.media_scope(final_ledger,final_expected,final_mapping,final_plan))
d=copy.deepcopy(final_ledger);d['media'].pop(next(iter(d['media'])))
reject('Actual17scope missingone registration rejected',lambda:v.media_scope(d,final_expected,final_mapping,final_plan))
final_owner=v.read_json(v.FINAL_OWNER_FILENAME)
final_owner_proof=accept('Actual final225Owner projection independently recomputed c102hash',
 lambda:v.owner_field_witnesses(final_ledger,final_mapping,{v.FINAL_OWNER_FILENAME:final_owner},final_expected))
b={'items':[{'id':'old','updated_at':'before','primary_image':{'media_id':'old-media'}}]};b['items_ru']=copy.deepcopy(b['items'])
p={'old':copy.deepcopy(b['items'][0]),'new':{'id':'new'}}
accept('Exactoldprojection preserved',lambda:v.old_preservation(b,p,{'new'},'en'))
for key,bad in [('updated_at','after'),('primary_image',{'media_id':'changed'})]:
 d=copy.deepcopy(p);d['old'][key]=bad;reject('Oldfielddrift '+key,lambda d=d:v.old_preservation(b,d,{'new'},'en'))
assert not net
out={'schema':'DIP_ACTUAL_SCHEMA_OFFLINE_GUARDS_V2','status':'PASS','at_utc':v.now(),'script_sha256':hashlib.sha256(S.read_bytes()).hexdigest(),
'check_count':len(checks),'checks':checks,'actual_sealed_batch_count':len(docs),'actual_raw_plan_rows':len(rows)+len(excluded),
'actual_effective_plan_rows':len(rows),'actual_excluded_candidates':sorted(excluded),'current_live_ledger_rows_at_test':len(live['new_items']),
'synthetic_completions_are_not_production_evidence':True,'final_actual_ledger_bound':v.FINAL_INPUTS_BOUND,'network_calls':0,'production_mutations':False,'source_preservation':source,
'actual_delegated79Owner_projection_check':delegate_proof,'actual_final225Owner_projection_check':final_owner_proof,
'actual_final_media_targets_checked':len(final_media),'actual_final_distinct_native_masters_checked':len(final_native),
'actual_final_ledger_sha256':final_ledger_sha,'actual_final_media_plan_sha256':final_plan_sha}
(W/'verifier-offline-guard-checks-v2.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:out[k] for k in ['status','check_count','script_sha256','actual_effective_plan_rows','network_calls']}))
