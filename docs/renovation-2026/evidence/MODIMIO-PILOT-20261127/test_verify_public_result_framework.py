"""MODIMIO pure framework guards. Synthetic actual UUID/Owner fixtures, never prodproof."""
from pathlib import Path
from copy import deepcopy
import importlib.util,json,hashlib,uuid
W=Path(__file__).resolve().parent;s=importlib.util.spec_from_file_location('verifier',W/'verify_public_result.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
results=[]
def check(name,fn,negative=False):
 try:fn()
 except m.VerificationFailure:
  if not negative:raise
 else:
  if negative:raise AssertionError('Expectedreject '+name)
 results.append({'name':name,'status':'PASS'})
plan=m.read_json('publication-plan-proposed232.json');plan=deepcopy(plan);plan['status']='SEALED_PURE_TEST_FIXTURE_NOT_REAL_PUBLICATION_PLAN'
source=m.read_json('source-review.json');series=m.read_json('series-actual-publication.json')['series'];base=m.read_json('preflight-public-catalogue.json');oldseries=m.read_json('preflight-old-series-ru-en.json')
expected=m.source_scope(plan,source,series,base)
ledger={'state':'ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION','publication_scope_sealed':True,'baseline_sha256':m.BASELINE_SHA256,
        'new_items':[{'candidate_id':c,'id':str(uuid.uuid5(uuid.NAMESPACE_URL,'TEST-FIXTURE-ONLY/'+c)),'state':'published'} for c in expected]}
mapping=m.actual_card_scope(ledger,expected)
fields=m.OWNER_FIELDS;inv={i:c for c,i in mapping.items()};vectors=[[i,*[expected[inv[i]]['catalogue_fields'][k] for k in fields]] for i in sorted(inv)]
hash=m.digest(json.dumps(vectors,ensure_ascii=False,separators=(',',':')).encode());owner={'actual_browser_authenticated_GET':True,'mismatches':[],'exact_fields_checked':232,'checked_fields':list(fields),'UUIDs':list(mapping.values()),'actual_owner_projection_sha256':hash,'expected_exact_sealed_plan_projection_sha256':hash}
def positive_mock_pipeline():
 rows=m.source_scope(plan,source,series,base);ids=m.actual_card_scope(ledger,rows);m.owner_scope(owner,rows,ids)
 assert m.media_scope([],{},ids,base)==set(ids)
 for locale,key in [('en','items'),('ru','items_ru')]:m.preserve_old_items(base,[*base[key],*[{'id':i} for i in ids.values()]],set(ids.values()),locale)
 for locale in ('en','ru'):
  olds=oldseries['series_'+locale];news=[{**olds[0],'id':s['id'],'manufacturer_id':m.MAKER} for s in series]
  m.preserve_old_series(olds,[*olds,*news],{s['id'] for s in series})
 code=m.digest((W/'verify_public_result.py').read_bytes());m.code_guard(code,code)
check('positive_complete_mock_pipeline_232_and3series_bothlocales',positive_mock_pipeline)
check('final_network_gate_remains_false',m.verify,True)
check('missing_Ownerproof_rejected',lambda:m.owner_scope(None,expected,mapping),True)
def changed_UUID():
 ids=deepcopy(mapping);c=next(iter(ids));ids[c]=str(uuid.uuid5(uuid.NAMESPACE_URL,'DIFFERENT-UUID'));m.owner_scope(owner,expected,ids)
check('changed_actual_UUID_not_hidden_by_valid19fields',changed_UUID,True)
def wrong_source():
 p=deepcopy(plan);p['items'][0]['source_issue_key']='NA001';m.source_scope(p,source,series,base)
check('changed_source_issue_key_rejected',wrong_source,True)
check('source_pin_change_rejected',lambda:m.read_json('source-review.json','0'*64),True)
check('code_changed_rejected',lambda:m.code_guard('1'*64,'2'*64),True)
def partial_cards():
 l=deepcopy(ledger);l['new_items'].pop();m.actual_card_scope(l,expected)
check('partial_actual_231cards_rejected',partial_cards,True)
def altered_sourcearticle():
 p=deepcopy(plan);p['items'][0]['catalogue_fields']['article_number']='UNVERIFIED_PATTERN';m.source_scope(p,source,series,base)
check('unverified_pattern_article_rejected',altered_sourcearticle,True)
def crossed_namespace():
 p=deepcopy(plan);r=next(x for x in p['items'] if x['source_issue_key']=='SNA019');r['catalogue_fields']['series_id']=next(s['id'] for s in series if s['key']=='NA');m.source_scope(p,source,series,base)
check('main019_special019_cannot_cross_series',crossed_namespace,True)
def changed_old():
 rows=deepcopy(base['items']);rows[0]['updated_at']='CHANGED';m.preserve_old_items(base,rows,set(),'en')
check('old_item_timestamp_change_rejected',changed_old,True)
def changed_oldseries():
 rows=deepcopy(oldseries['series_ru']);rows[0]['updated_at']='CHANGED';m.preserve_old_series(oldseries['series_ru'],rows,set())
check('old_series_RU_timestamp_change_rejected',changed_oldseries,True)
check('partial_media_not_silently_zeroed',lambda:m.media_scope([{'candidate_id':next(iter(mapping))}],{},mapping,base),True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();receipt={'schema':'MODIMIO_FINAL_VERIFIER_FRAMEWORK_OFFLINE_GUARDS_V1','status':'PASS_FRAMEWORK_MOCK_ONLY_FINAL_INPUTS_UNBOUND','tests':results,'tests_passed':len(results),'verifier_sha256':sha(W/'verify_public_result.py'),'test_helper_sha256':sha(Path(__file__)),'actual_proposed_source_field_scope_checked':232,'actual_final_owner_or_actual_complete_media_proof_checked':False,'UUID_and_Owner_witnesses_are_explicit_synthetic_fixtures':True,'final_actual_inputs_bound':False,'final_public_capture_implemented':False,'HTTP_requests':0,'production_mutations':False}
p=W/'verifier-framework-offline-guards.json';p.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n');print(json.dumps({'status':receipt['status'],'tests_passed':len(results),'script_sha256':receipt['verifier_sha256'],'guard_sha256':sha(p),'test_helper_sha256':receipt['test_helper_sha256']}))
