"""Independent offline comparison against the sealed plan, not queue producer code."""
import collections,csv,datetime,hashlib,json,pathlib,sys
W=pathlib.Path(__file__).resolve().parent
def load(n):return json.loads((W/n).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
p=load('publication-plan.json');by={r['candidate_id']:r for r in p['items']};assert len(by)==62
a=load('existing-media-audit-final.json');assert a['publication_plan_sha256']==sha(W/'publication-plan.json')
assert {r['candidate_id'] for r in a['rows']}==set(by)
adopted={r['candidate_id'] for r in a['rows'] if r['status']=='ROOT_ADOPTED_EXISTING_NATIVE'}
reviews={r['candidate_id'] for r in a['rows'] if r['status']=='DONOR_REVIEW_NO_UPLOAD'}
assert len(adopted)==5 and reviews=={'ELECON-BASE-KAMAZ5410-TRACTOR'}
with (W/'image-needed-queue.csv').open(encoding='utf-8-sig',newline='') as f:q=list(csv.DictReader(f))
mp=load('future-image-group-mapping.json');pol=load('future-image-policy-adoption.json');v=load('image-needed-queue-validation.json');ledger=load('production-mutation-ledger.json');actual={r['candidate_id']:r['id'] for r in ledger['new_items']}
assert v['queue_sha256']==sha(W/'image-needed-queue.csv') and v['mapping_sha256']==sha(W/'future-image-group-mapping.json') and v['policy_sha256']==sha(W/'future-image-policy-adoption.json')
assert len(q)==57 and {r['candidate_id'] for r in q}==set(by)-adopted
assert len({r['candidate_id'] for r in q})==57 and len(mp['groups'])==57
assert {g['group_id'] for g in mp['groups']}=={r['future_image_group_id'] for r in q}
assert len({r['future_image_group_id'] for r in q})==57
assert all(len(g['candidate_ids'])==1 and not g['new_generation_allowed'] for g in mp['groups'])
for r in q:
 f=by[r['candidate_id']]['catalogue_fields']
 assert r['display_name_ru']==f['display_name_ru'] and r['display_name_en']==f['display_name_en']
 assert r['prototype_model']==(f['prototype_model'] or '')
 assert r['source_factory_article_number']=='' and r['source_colour_name']==''
 assert r['new_generation_allowed']=='false' and sha(W/r['factual_photo_path'])==r['factual_photo_sha256']
 if r['actual_item_uuid']:assert r['actual_item_uuid']==actual[r['candidate_id']]
for r in a['rows']:
 if r['candidate_id'] in adopted:assert sha(pathlib.Path(r['native_path']))==r['native_sha256']
assert collections.Counter(r['work_class'] for r in q)=={'FUTURE_NEW_MASTER_PLANNING':56,'KNOWN_DONOR_REVIEW':1}
assert pol['counts']==dict(cohort=62,adopted_existing_images=5,gap_cards=57,new_master_planning_slots=56,known_donor_review_slots=1,total_slots=57,cross_card_group_savings_in_this_queue=0)
complete=all(r['actual_item_uuid'] for r in q)
assert complete==v['uuid_binding_complete']==mp['uuid_binding_complete']
out=dict(schema='ELECON_INDEPENDENT_TARGETED_QUEUE_REVIEW_V1',status='PASS_QUEUE_LOGIC_EXACT62_SCOPE_FULL_UUID_BINDING' if complete else 'PASS_QUEUE_LOGIC_EXACT62_SCOPE_PARTIAL_UUID_CHRONOLOGY',at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),reviewer='source-agent',inputs={n:sha(W/n) for n in ['publication-plan.json','existing-media-audit-final.json','image-needed-queue.csv','future-image-group-mapping.json','future-image-policy-adoption.json','image-needed-queue-validation.json']},checks=dict(exact62_scope=True,adopted5_complement_exact57=True,groups57_single_member=True,new_master_planning56_and_review1=True,review_exact_KAMAZ5410_tractor=True,all57_names_prototypes_null_articles_colours_match_effective_fields=True,all57_source_photo_bytes_match=True,all5_adopted_native_original_bytes_match=True,no_new_generation_authorised=True,known_actual_UUIDs_match_ledger=True),actual_queue_uuid_binding=dict(complete=complete,known=sum(bool(r['actual_item_uuid']) for r in q),pending=sum(not r['actual_item_uuid'] for r in q)),scope_limits=['Structural/factual-relationship and byte-identity review only; does not independently repeat all15native body/style visual decisions.','Root-adopted5media are proposed bindings until actual publication is independently evidenced by Owner ledger and final public verifier.','Partial UUIDbinding, if present, must be refreshed and rehashed after all62actualrecords.','57slots are conservative planning, not a proven minimum or generation-call budget.'],production_mutations=False,network_requests=0,generation_calls=0)
name=sys.argv[1] if len(sys.argv)>1 else ('independent-queue-review-final.json' if complete else 'independent-queue-review-initial.json')
t=W/name;assert not t.exists();t.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(t.name,sha(t),out['status'],out['actual_queue_uuid_binding'])
