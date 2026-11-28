"""Seven bounded schema checks. Not a final Owner, publication or transport test."""
from pathlib import Path
from datetime import datetime,timezone
import copy,hashlib,importlib.util,json
W=Path(__file__).resolve().parent;S=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def module(name):
 s=importlib.util.spec_from_file_location(name,W/(name+'.py'));v=importlib.util.module_from_spec(s);s.loader.exec_module(v);return v
v=module('verify_public_result');a=module('capture_and_verify_public');read=lambda p:json.loads(p.read_text());source=read(W/'source10-finite-factual-review.json');b=read(W.parent/'icv-models-pilot-20261128/preflight-public-catalogue.json');maker='00000000-0000-4000-8000-000000000001';items=copy.deepcopy(read(W/'new2-field-review-proposal-unbound.json')['items']);plan={'status':'SEALED_SYNTHETIC_SCHEMA_FIXTURE_ONLY','items':[{'candidate_id':r['candidate_id'],'fields':{**r['catalogue_fields'],'manufacturer_id':maker}}for r in items]};disp={'approved_candidate_ids':sorted(v.NEW_IDS),'hold_source_ids':sorted(v.HOLD_IDS),'existing_source_to_uuid':{r['source_record_id']:r['existing_UUID']for r in source['rows']if r['source_record_id']in v.EXISTING_IDS},'source_to_cards':{c:([c]if c in v.NEW_IDS else[])for c in v.SOURCE_IDS}};checks=[]
def check(label,fn,reject=False):
 try:fn()
 except RuntimeError:
  assert reject;checks.append({'check':label,'result':'PASS_REJECTED'})
 else:assert not reject;checks.append({'check':label,'result':'PASS_ACCEPTED'})
check('Two new, three unchanged existing and five HOLD source classes',lambda:v.source_scope(plan,disp,source,b,maker))
d=copy.deepcopy(disp);d['source_to_cards']['PRG-C0003']=['PRG-C0001'];check('Existing umbrella remake cannot create a new card',lambda:v.source_scope(plan,d,source,b,maker),True)
d=copy.deepcopy(disp);d['source_to_cards']['PRG-C0006']=['PRG-C0001'];check('HOLD cannot create a card',lambda:v.source_scope(plan,d,source,b,maker),True)
bad=copy.deepcopy(b);uid=disp['existing_source_to_uuid']['PRG-C0003'];next(r for r in bad['items_ru']if r['id']==uid)['updated_at']='CHANGED';check('Existing remake timestamp cannot drift',lambda:v.source_scope(plan,disp,source,bad,maker),True)
check('Guessed or absent maker UUID refused',lambda:v.source_scope(plan,disp,source,b,None),True)
check('Pure guard entry point refuses HTTP',v.verify,True)
saved_gate=a.FINAL_HTTP_REVIEWED;a.FINAL_HTTP_REVIEWED=False
try:
 try:a.main()
 except AssertionError:checks.append({'check':'Unreviewed adapter gate refuses before any input/network access','result':'PASS_REJECTED'})
 else:raise AssertionError('Unbound HTTP gate accepted')
finally:a.FINAL_HTTP_REVIEWED=saved_gate
receipt={'schema':'PROGRESS_SEVEN_PROVISIONAL_SCHEMA_CHECKS_V1','status':'PASS_PROVISIONAL_SCHEMA_ONLY','at_utc':datetime.now(timezone.utc).isoformat(),'tests_passed':len(checks),'tests':checks,'test_helper_sha256':S(Path(__file__)),'framework_sha256':S(W/'verify_public_result.py'),'adapter_sha256':S(W/'capture_and_verify_public.py'),'provisional_ICV_baseline_sha256':S(W.parent/'icv-models-pilot-20261128/preflight-public-catalogue.json'),'fresh_Progress_baseline_not_available':True,'synthetic_maker_UUID_fixture':True,'actual_Owner_or_publication_or_NET_claim':False,'full_transport_mock_executed':False,'HTTP_requests':0,'production_mutations':False};p=W/'provisional-schema-checks.json';assert not p.exists();p.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n');print(json.dumps({'tests_passed':len(checks),'framework':receipt['framework_sha256'],'adapter':receipt['adapter_sha256'],'receipt':S(p)}))
