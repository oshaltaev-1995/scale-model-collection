"""Progress pure guards, UNBOUND. Two new originals; three existing remakes stay intact."""
from pathlib import Path
import hashlib,importlib.util,re
W=Path(__file__).resolve().parent
SHARED_GUARDS_SHA='4d2dc4307fdf33784ed9a6d8e4fa346e4e27aec77b66fa07f8238ec37dec6f0b'
def require(ok,label):
 if not ok:raise RuntimeError(label)
def reviewed_shared_guards():
 p=W.parent/'icv-models-pilot-20261128/verify_public_result.py';require(hashlib.sha256(p.read_bytes()).hexdigest()==SHARED_GUARDS_SHA,'Reviewed ICV pure helper changed');s=importlib.util.spec_from_file_location('progress_shared_pure_guards',p);v=importlib.util.module_from_spec(s);s.loader.exec_module(v);return v
shared=reviewed_shared_guards();OWNER_FIELDS=shared.OWNER_FIELDS
owner_scope=shared.owner_scope;native_original_scope=shared.native_original_scope
preserve_old_items=shared.preserve_old_items;preserve_old_series=shared.preserve_old_series
series_projection=shared.series_projection;reviewed_public_helpers=shared.reviewed_public_helpers
SOURCE_IDS={f'PRG-C{i:04d}'for i in range(1,11)}
NEW_IDS={'PRG-C0001','PRG-C0002'};EXISTING_IDS={'PRG-C0003','PRG-C0004','PRG-C0005'};HOLD_IDS=SOURCE_IDS-NEW_IDS-EXISTING_IDS

def source_scope(plan,disposition,factual,baseline,maker):
 require(isinstance(maker,str)and re.fullmatch(r'[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}',maker),'Actual maker UUID required; no guessed identity')
 require(plan['status'].startswith('SEALED_'),'Unsealed fields')
 rows={r['candidate_id']:r['fields']for r in plan['items']};facts={r['source_record_id']:r for r in factual['rows']}
 require(len(rows)==len(plan['items'])==2 and set(rows)==NEW_IDS and len(facts)==10 and set(facts)==SOURCE_IDS,'Two new / ten source coverage differs')
 require(len(disposition['approved_candidate_ids'])==2 and set(disposition['approved_candidate_ids'])==NEW_IDS and len(disposition['hold_source_ids'])==5 and set(disposition['hold_source_ids'])==HOLD_IDS,'CREATE and HOLD categories differ')
 expected_existing={c:facts[c]['existing_UUID']for c in EXISTING_IDS}
 require(disposition['existing_source_to_uuid']==expected_existing and len(set(expected_existing.values()))==3,'Three existing identities differ')
 require(disposition['source_to_cards']=={c:([c]if c in NEW_IDS else[])for c in SOURCE_IDS},'Existing/HOLD sources must not create cards')
 bm={r['id']:r for r in baseline['items_ru']}  # Source preserved-existing snapshots are explicitly RU projections.
 for c,uid in expected_existing.items():
  require(facts[c]['recommendation']=='EXISTS_KEEP_UNCHANGED'and uid in bm and bm[uid]==facts[c]['preserved_existing_public_record'],'Existing remake public record changed')
  require(bm[uid]['manufacturer_id']!=maker,'Do not reassign existing umbrella remakes to new Progress maker')
 brands={r['id']for r in baseline['brands']};scales={r['id']for r in baseline['scales']}
 for c,f in rows.items():
  require(set(f)==set(OWNER_FIELDS)and f['manufacturer_id']==maker,'Wrong Owner19 contract/maker')
  require(all(f[k]is None for k in('series_id','article_number','issue_number','release_date','prototype_production_years','prototype_production_years_source')),'Unverified series/article/dates/years')
  require(f['aliases']==[]and f['display_order']==0 and f['editorial_state']=='published','Unapproved aliases/order/state')
  require((f['brand_id']is None or f['brand_id']in brands)and f['scale_id']in scales,'Unknown lookup UUID')
  require(all(isinstance(f[k],str)and f[k]for k in('name','display_name_ru','display_name_en','description_ru','description_en','prototype_model')),'Missing bilingual fields/prototype')
 return rows,expected_existing

def actual_card_scope(ledger,expected,maker,baseline):
 require(ledger['status']=='ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION'and ledger['publication_scope_sealed']is True,'Actual scope not frozen')
 require(ledger['manufacturer']['id']==maker and ledger['series_created']==ledger['generation_calls']==0,'Maker/series/generation differs')
 mapping={}
 for r in ledger['items']:
  require(r['candidate_id']in expected and r['candidate_id']not in mapping and r['published_status_observed']is True and re.fullmatch(r'[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}',r['id']),'Invalid actual publication row')
  mapping[r['candidate_id']]=r['id']
 require(set(mapping)==set(expected)and len(set(mapping.values()))==2 and not set(mapping.values())&{r['id']for r in baseline['items']},'Incomplete/duplicate/old target UUID')
 return mapping

def media_scope(approved,actual,mapping,baseline,adoptions):
 require(isinstance(approved,list)and len(approved)<=1 and{r['candidate_id']for r in approved}<={'PRG-C0001'},'Only root-adopted VAZ original eligible, zero or one binding')
 return shared.media_scope(approved,actual,mapping,baseline,adoptions)

def generic_maker_scope(baseline,current,maker):
 require(len(current)==len({r['id']for r in current})and{r['id']for r in current}=={r['id']for r in baseline['generic_manufacturer_listing']}|{maker},'Generic maker listing differs')

def verify():raise RuntimeError('Pure Progress guards only. Fresh Progress baseline, actual maker and reviewed root binding required; no HTTP.')
if __name__=='__main__':verify()
