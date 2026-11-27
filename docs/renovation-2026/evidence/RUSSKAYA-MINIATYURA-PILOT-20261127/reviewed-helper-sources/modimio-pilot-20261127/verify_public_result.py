#!/usr/bin/env python3
"""MODIMIO final-verification framework. Exact source232; actual final inputs UNBOUND.

Only pure local guards are implemented here. Final public capture is intentionally
unavailable until actual complete Owner/card/media inputs are bound and reviewed.
No source archive code, authenticated CLI, browser cookies, or private DB access.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,json,re
from pathlib import Path
WORK=Path(__file__).resolve().parent
MAKER='c33e5546-201e-4808-8ee1-4b2fa31f0876'
BASELINE_SHA256='e1646c03b8e518d58c84f1f77954d2351f3dca34e3e8d0bbed2ab2362b3299d8'
OLD_SERIES_SHA256='891223aa625832cba3dd7d6b17b7e78663bafa19611e2cb8b57a5acf70061985'
SOURCE_REVIEW_SHA256='8f4e524c24920bfee256423337a33f0f8f291be5b0b2c1868c146ca6e08dcb4d'
SERIES_OWNER_SHA256='849fd48cfc186a01078cd51c7b8b04cd3d4a4f9818658d43c74b9192da12283c'
PUBLIC_HELPER_SHA256='e66227790db54762f4e9aa57c6ca6745b9c60bf2a1c6f49f85fc53cb49d44e01'
FINAL_INPUTS_BOUND=False
FINAL_CAPTURE_IMPLEMENTED=False
FINAL_PLAN_FILENAME=None
FINAL_PLAN_SHA256=None
FINAL_LEDGER_SHA256=None
FINAL_OWNER_FILENAME=None
FINAL_OWNER_SHA256=None
FINAL_MEDIA_PLAN_FILENAME=None
FINAL_MEDIA_PLAN_SHA256=None
FINAL_MEDIA_COUNT=None
FINAL_NATIVE_COUNT=None
OWNER_FIELDS=('manufacturer_id','name','display_name_ru','display_name_en','description_ru','description_en','brand_id','scale_id','series_id','article_number','issue_number','prototype_model','colour_name','prototype_production_years','prototype_production_years_source','release_date','aliases','display_order','editorial_state')
SERIES_FIELDS=('id','manufacturer_id','name','created_at','updated_at','description','display_name','release_state','catalogue_completeness','expected_item_count','release_start','release_end','release_date_precision','logo_source_url','logo_attribution')
class VerificationFailure(RuntimeError):pass
def digest(raw):return hashlib.sha256(raw).hexdigest()
def require(ok,label):
    if not ok:raise VerificationFailure(label)
def read_json(name,sha=None):
    raw=(WORK/name).read_bytes()
    if sha:require(digest(raw)==sha,'Frozen input SHA differs: '+name)
    return json.loads(raw)
def reviewed_public_helpers():
    path=WORK.parent/'aist-pilot-20261127/verify_public_result.py'
    require(digest(path.read_bytes())==PUBLIC_HELPER_SHA256,'Reviewed GET/projection/image-decode helper changed')
    spec=importlib.util.spec_from_file_location('reviewed_public_transport',path)
    h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
    # Only h.paged/get_json/item_projection/maker_projection/inspect_image may be used.
    # Never call h.verify/local_inputs/source guards from another manufacturer's run.
    return h

def series_projection(row):
    require(all(k in row for k in SERIES_FIELDS),'Missing actual series public field')
    require('logo_url' in row or 'public_logo_present' in row,'Series logo projection missing')
    return {**{k:row[k] for k in SERIES_FIELDS},'public_logo_present':bool(row['logo_url']) if 'logo_url' in row else row['public_logo_present']}

def source_scope(plan,review,series,baseline):
    require(plan['status'].startswith('SEALED_'),'Source plan not sealed')
    require(len(review['rows'])==len({r['source_issue_key'] for r in review['rows']})==235,'Original235 issue coverage differs')
    facts={r['candidate_id']:r for r in review['rows']}
    allowed={c:r for c,r in facts.items() if r['disposition']=='RECOMMEND_CREATE_CONFIRMED_NUMBERED_ISSUE'}
    require(len(allowed)==232 and {r['source_issue_key'] for r in review['rows'] if r['disposition']=='HOLD_ANNOUNCED_NOT_RELEASED'}=={'LG129','NA086','SNA020'},'Current232approved/3future source scope differs')
    require(len(review['reissues'])==11 and all(r['proposed_action']=='HOLD_ADDITIONAL_BASE_ITEM' for r in review['reissues']),'Unapproved reissue expansion')
    rows={r['candidate_id']:r for r in plan['items']}
    require(len(rows)==len(plan['items'])==232 and set(rows)==set(allowed),'Missing/extra source candidate or held issue recreated')
    smap={r['key']:r for r in series};require(set(smap)=={'LG','NA','SNA'} and len({r['id'] for r in series})==3,'Actual3series namespace binding required')
    brands={r['id'] for r in baseline['brands']};scales={r['id'] for r in baseline['scales']};issues=set()
    for c,r in rows.items():
        f=r['catalogue_fields'];s=allowed[c];key=r['source_issue_key'];prefix=next(x for x in ('SNA','NA','LG') if key.startswith(x))
        require(key==s['source_issue_key'] and set(OWNER_FIELDS)<=set(f) and f['manufacturer_id']==MAKER,'Wrong source/card/maker fields')
        require(f['series_id']==smap[prefix]['id'] and smap[prefix]['manufacturer_id']==MAKER
                and f['issue_number']==str(s['issue_number']),'Actual series+issue differs')
        pair=(f['series_id'],f['issue_number']);require(pair not in issues,'Repeated(series,issue)');issues.add(pair)
        require(f['article_number']==s['factory_article_verified'] and f['release_date']==s['proposed_release_date']
                and f['colour_name']==s['proposed_colour_name'],'Article/date/colour differs from actual source proof')
        require(f['scale_id'] in scales and (f['brand_id'] is None or f['brand_id'] in brands),'Unknown canonical brand/scale UUID')
        require(f['prototype_production_years'] is None and f['prototype_production_years_source'] is None
                and f['aliases']==[] and f['display_order']==0 and f['editorial_state']=='published','Unapproved years/alias/order/state')
        require(all(isinstance(f[k],str) and f[k] for k in ('name','display_name_ru','display_name_en','description_ru','description_en','prototype_model')),'Missing bilingual source fields')
    return rows

def actual_card_scope(ledger,expected):
    require(ledger['state']=='ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION'
            and ledger['publication_scope_sealed'] is True and ledger['baseline_sha256']==BASELINE_SHA256,'Root final scope not frozen')
    mapping={}
    for r in ledger['new_items']:
        c=r['candidate_id'];uid=r['id']
        require(c in expected and c not in mapping and r['state']=='published'
                and re.fullmatch(r'[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}',uid),'Wrong/duplicate/unpublished actual card')
        mapping[c]=uid
    require(set(mapping)==set(expected) and len(set(mapping.values()))==len(mapping),'Partial/duplicate actual card UUID set')
    return mapping

def owner_scope(owner,expected,mapping):
    require(owner is not None and owner['actual_browser_authenticated_GET'] is True and owner['mismatches']==[]
            and owner['exact_fields_checked']==len(expected) and tuple(owner['checked_fields'])==OWNER_FIELDS,'Actual complete Owner19 proof required')
    require(len(owner['UUIDs'])==len(set(owner['UUIDs']))==len(expected) and set(owner['UUIDs'])==set(mapping.values()),'Owner UUID coverage differs')
    inverse={i:c for c,i in mapping.items()};vectors=[[i,*[expected[inverse[i]]['catalogue_fields'][k] for k in OWNER_FIELDS]] for i in sorted(inverse)]
    sha=digest(json.dumps(vectors,ensure_ascii=False,separators=(',',':')).encode())
    require(sha==owner['actual_owner_projection_sha256']==owner['expected_exact_sealed_plan_projection_sha256'],'Actual Owner19 hash differs from independently recomputed sealed fields')
    return sha

def media_scope(approved,actual,mapping,baseline):
    # Empty approved scope must be explicit, never inferred from a partial ledger.
    require(isinstance(approved,list) and isinstance(actual,dict),'Explicit0orNapproved rows +actual map required')
    planned={r['candidate_id']:r for r in approved};require(len(planned)==len(approved) and set(actual)==set(planned),'Incomplete/duplicate/unplanned media')
    donors={r['id']:r for r in baseline['items']}
    for c,p in planned.items():
        a=actual[c];require(c in mapping and a['target_item_id']==p['target_actual_uuid']==mapping[c]
            and a['state']=='published' and a['original_sha256']==p['source_original_sha256']
            and a['actual_owner_original_sha_witness'] is True,'Actual media target/originalSHA witness differs')
        require(p['source_item_id'] in donors and donors[p['source_item_id']]['primary_image']['media_id']==p['source_media_id'],'Donor binding differs from preflight')
        require(p['content_kind']=='prototype_illustration' and p['prototype_granularity']=='base_vehicle'
            and p['rights_basis']=='generated' and p['new_generation_allowed'] is False,'Image scope/rights/newgeneration differs')
    require(len({a['media_id'] for a in actual.values()})==len(actual),'Target mediaUUID repeated')
    return set(mapping)-set(planned)

def preserve_old_items(baseline,current,approved_new_ids,locale):
    old={r['id']:r for r in baseline['items_ru' if locale=='ru' else 'items']}
    require(len(current)==len({r['id'] for r in current}),'Duplicate current publicUUID')
    actual={r['id']:r for r in current}
    require(set(actual)==set(old)|set(approved_new_ids) and not set(old)&set(approved_new_ids),'Added/removed/overlapping public UUID')
    require(all(actual[i]==r for i,r in old.items()),'Old public fields/timestamps/media changed')

def preserve_old_series(baseline,current,new_series_ids):
    old={r['id']:series_projection(r) for r in baseline};actual={r['id']:series_projection(r) for r in current}
    require(len(actual)==len(current) and set(actual)==set(old)|set(new_series_ids)
            and not set(old)&set(new_series_ids),'Old/new publicseriesUUIDs differ')
    require(all(actual[i]==r for i,r in old.items()),'Old series fields/timestamps/logo presence changed')

def code_guard(expected_code_sha,actual_code_sha):
    require(actual_code_sha==expected_code_sha,'Verifier code changed during public capture')

def final_input_gate():
    require(FINAL_INPUTS_BOUND is True and FINAL_CAPTURE_IMPLEMENTED is True,'Final MODIMIO actualinputs/publiccapture adapter unavailable; noHTTP permitted')
    require(all(isinstance(s,str) and re.fullmatch(r'[0-9a-f]{64}',s) for s in
        (FINAL_PLAN_SHA256,FINAL_LEDGER_SHA256,FINAL_OWNER_SHA256)),'Exact final plan/ledger/Owner pins missing')
    require(FINAL_OWNER_FILENAME=='owner-final232-readback.json','Complete exact Owner232 witness filename required')
    require(isinstance(FINAL_MEDIA_COUNT,int) and FINAL_MEDIA_COUNT>=0 and isinstance(FINAL_NATIVE_COUNT,int)
        and 0<=FINAL_NATIVE_COUNT<=FINAL_MEDIA_COUNT,'Actual final media/native counts not bound')
    require((FINAL_MEDIA_COUNT==0 and FINAL_NATIVE_COUNT==0 and FINAL_MEDIA_PLAN_SHA256 is None)
        or (FINAL_MEDIA_COUNT>0 and isinstance(FINAL_MEDIA_PLAN_SHA256,str) and re.fullmatch(r'[0-9a-f]{64}',FINAL_MEDIA_PLAN_SHA256)),
        'Explicit final0orNmedia pin required')

def verify():
    final_input_gate()
    # Final HTTP implementation follows actual frozen input schemas; no fake PASS.
    raise VerificationFailure('MODIMIO final publiccapture implementation remains pending; noHTTP performed')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    verify()
