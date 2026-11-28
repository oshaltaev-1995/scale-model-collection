#!/usr/bin/env python3
"""Nashi Gruzoviki pure guards. Actual baseline/maker and HTTP binding UNBOUND.

Import performs no HTTP. Root must freeze actual45/0..4 inputs and separately
review an external binding receipt before the adapter can capture public data.
The old3392 reference is explicitly excluded as an actual NG baseline.
"""
from __future__ import annotations
import hashlib, importlib.util, json, re
from pathlib import Path

WORK = Path(__file__).resolve().parent
MAKER = None
BASELINE_SHA256 = None
PROVISIONAL_BASELINE_SHA256 = '84a3881857e8b360d6c28b39fd70f9acb7bb085a2dd237265d62ef47140b9df7'
PUBLIC_HELPER_SHA256 = 'e66227790db54762f4e9aa57c6ca6745b9c60bf2a1c6f49f85fc53cb49d44e01'
FINAL_INPUTS_BOUND = True
FINAL_CAPTURE_IMPLEMENTED = True
FINAL_BINDING_SHA256 = None
OWNER_FIELDS = ('manufacturer_id','name','display_name_ru','display_name_en','description_ru','description_en','brand_id','scale_id','series_id','article_number','issue_number','prototype_model','colour_name','prototype_production_years','prototype_production_years_source','release_date','aliases','display_order','editorial_state')
SERIES_FIELDS = ('id','manufacturer_id','name','created_at','updated_at','description','display_name','release_state','catalogue_completeness','expected_item_count','release_start','release_end','release_date_precision','logo_source_url','logo_attribution')
SOURCE_IDS = frozenset('NG-TR'+str(n) for n in range(1001,1047) if n != 1029)
POTENTIAL_MEDIA_CANDIDATES = frozenset({'NG-TR1007','NG-TR1019','NG-TR1028','NG-TR1046'})


class VerificationFailure(RuntimeError): pass
def digest(raw): return hashlib.sha256(raw).hexdigest()
def require(ok, label):
    if not ok: raise VerificationFailure(label)
def reviewed_public_helpers():
    """Import definitions only; importing this helper performs no HTTP."""
    path = WORK.parent / 'aist-pilot-20261127/verify_public_result.py'
    require(digest(path.read_bytes()) == PUBLIC_HELPER_SHA256, 'Reviewed helper changed')
    spec = importlib.util.spec_from_file_location('ng_reviewed_transport', path)
    h = importlib.util.module_from_spec(spec); spec.loader.exec_module(h)
    return h

def source_scope(plan, disposition, baseline):
    require(isinstance(MAKER,str) and re.fullmatch(r'[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}',MAKER), 'Actual maker binding missing')
    require(plan['status'].startswith('SEALED_'), 'Final fields not sealed')
    rows = {r['candidate_id']: r['fields'] for r in plan['rows']}
    require(rows and len(rows) == len(plan['rows']), 'Empty/duplicate final candidate')
    require(disposition['source_rows'] == 45 and set(disposition['source_to_cards']) == SOURCE_IDS,
            'Original45 source coverage differs; TR1029 is not a candidate')
    approved = disposition['approved_candidate_ids']; held = disposition['hold_source_ids']
    require(set(rows) == SOURCE_IDS and held == [] and not disposition.get('confirmed_aliases'), 'Expected all45 self-cards, zero HOLD/aliases')
    require(all(targets == [source_id] for source_id,targets in disposition['source_to_cards'].items()), 'NG has no derived/merged/merchant cards')
    require(len(approved) == len(set(approved)) and set(approved) == set(rows), 'Approved card set differs')
    require(len(held) == len(set(held)) and set(held) <= SOURCE_IDS, 'Invalid/duplicate held source')
    mapped = set()
    for source_id, targets in disposition['source_to_cards'].items():
        require(isinstance(targets, list) and len(targets) == len(set(targets)) and set(targets) <= set(rows),
                'Invalid source-to-card relation')
        require(bool(targets) == (source_id not in held), 'Held source creates card or source is unexplained')
        mapped.update(targets)
    require(mapped == set(rows), 'Derived card lacks original source relation')
    # The finite NG source relation is exactly45 self-cards; no sequence-gap,
    # merchant-code or colour Cartesian expansion is accepted.
    brands = {r['id'] for r in baseline['brands']}; scales = {r['id'] for r in baseline['scales']}
    for fields in rows.values():
        require(set(OWNER_FIELDS) == set(fields) and fields['manufacturer_id'] == MAKER,
                'Missing Owner fields/wrong manufacturer')
        require(all(fields[k] is None for k in ('series_id','issue_number','article_number','release_date','prototype_production_years','prototype_production_years_source')), 'Unapproved series/numbering/article/date/years')
        require(fields['brand_id'] is None or fields['brand_id'] in brands, 'Unknown brand UUID')
        require(fields['scale_id'] in scales and next(r['denominator'] for r in baseline['scales'] if r['id'] == fields['scale_id']) == 43, 'Unknown or non43 scale UUID')
        require(fields['display_order'] == 0 and fields['editorial_state'] == 'published'
                and fields['aliases'] == [], 'Unapproved order/state/alias type')
        require(all(isinstance(fields[k], str) and fields[k] for k in
                    ('name','display_name_ru','display_name_en','description_ru','description_en','prototype_model')),
                'Missing bilingual fields/prototype')
    return rows

def actual_card_scope(ledger, expected):
    require(ledger['status'] == 'ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION'
            and ledger['publication_scope_sealed'] is True, 'Actual publication scope not frozen')
    require(ledger['manufacturer']['id'] == MAKER and ledger['series_created'] == 0
            and ledger['generation_calls'] == 0, 'Wrong maker/unapproved series/generation')
    mapping = {}
    for row in ledger['items']:
        c, uid = row['candidate_id'], row['id']
        require(c in expected and c not in mapping and row['published_status_observed'] is True
                and re.fullmatch(r'[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}', uid),
                'Unexpected/duplicate/unpublished actual card')
        mapping[c] = uid
    require(set(mapping) == set(expected) and len(set(mapping.values())) == len(mapping), 'Incomplete/duplicate actual UUIDs')
    return mapping

def owner_scope(owner, expected, mapping):
    require(owner is not None and owner['actual_browser_authenticated_GET'] is True
            and owner['mismatches'] == [] and tuple(owner['checked_fields']) == OWNER_FIELDS,
            'Actual complete Owner19 evidence required')
    require(owner['exact_fields_checked'] == len(expected)
            and len(owner['UUIDs']) == len(set(owner['UUIDs'])) == len(expected)
            and set(owner['UUIDs']) == set(mapping.values()), 'Owner UUID/field coverage differs')
    inverse = {uid:c for c,uid in mapping.items()}
    vectors = [[uid,*[expected[inverse[uid]][k] for k in OWNER_FIELDS]] for uid in sorted(inverse)]
    actual = digest(json.dumps(vectors,ensure_ascii=False,separators=(',',':')).encode())
    require(actual == owner['actual_owner_projection_sha256']
            == owner['expected_exact_sealed_plan_projection_sha256'], 'Owner19 independently recomputed hash differs')
    return actual

def media_scope(approved, actual, mapping, baseline, visual_adoptions):
    """Explicit empty list+map supports zero; any incomplete nonzero scope fails."""
    require(isinstance(approved,list) and isinstance(actual,dict), 'Explicit 0-or-N media scope required')
    require(0 <= len(approved) <= 4, 'Only explicit zero-to-four accepted bindings supported')
    planned = {r['candidate_id']:r for r in approved}
    require(set(planned) <= POTENTIAL_MEDIA_CANDIDATES, 'Unreviewed target outside four finite NG proposals')
    require(len(planned) == len(approved) and set(actual) == set(planned), 'Partial/duplicate/unplanned media')
    require(set(visual_adoptions) == set(planned), 'Exact root visual-adoption scope required')
    donors = {r['id']:r for r in baseline['items']}
    for c,p in planned.items():
        a = actual[c]; v = visual_adoptions[c]
        require(c in mapping and a['target_item_id'] == p['target_actual_uuid'] == mapping[c]
                and a['published_status_observed'] is True and a['actual_owner_original_sha_witness'] is True,
                'Wrong/unpublished target or absent actual original witness')
        require(a['original_sha256'] == p['source_original_sha256']
                and a['source_item_id'] == p['source_item_id'] and a['source_media_id'] == p['source_media_id'],
                'Owner/source original binding differs')
        require(p['source_item_id'] in donors and donors[p['source_item_id']]['primary_image'] is not None
                and donors[p['source_item_id']]['primary_image']['media_id'] == p['source_media_id'],
                'Source media not current baseline donor')
        require(p['content_kind'] == 'prototype_illustration' and p['prototype_granularity'] == 'base_vehicle'
                and p['rights_basis'] == 'generated' and p['new_generation_allowed'] is False,
                'Unapproved content/granularity/rights/generation')
        require(v['accepted'] is True and all(v[k] == p[k] for k in
                ('source_item_id','source_media_id','source_original_sha256')),
                'Root body/config adoption differs from upload')
    require(len({r['media_id'] for r in actual.values()}) == len(actual) and all(re.fullmatch(r'[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}', r['media_id']) for r in actual.values()), 'Invalid/repeated target media UUID')
    return set(mapping) - set(planned)

def native_original_scope(approved, trace_rows):
    """Validate unchanged PNG plus literal registered/published source objects."""
    from io import BytesIO
    from PIL import Image
    def pointer_object(raw,pointer):
        obj=json.loads(raw)
        require(isinstance(pointer,str) and (pointer == '' or pointer.startswith('/')), 'Invalid historical pointer')
        for part in (pointer[1:].split('/') if pointer else []):
            part=part.replace('~1','/').replace('~0','~')
            obj=obj[int(part)] if isinstance(obj,list) else obj[part]
        return obj
    for p in approved:
        matches=[r for r in trace_rows if r['source_item_id']==p['source_item_id'] and r['source_media_id']==p['source_media_id']]
        require(len(matches)==1, 'Unique native lineage missing')
        t=matches[0]
        if 'canonical_native' in t:
            native=t['canonical_native']
            proofs=t.get('historical_metadata_evidence',t.get('literal_historical_proofs',[]))
        else:
            candidates=[r for r in t.get('native_candidates',[]) if r['canonical_native']['sha256']==p['source_original_sha256']]
            require(len(candidates)==1, 'Unique exact native candidate missing')
            native=candidates[0]['canonical_native'];proofs=candidates[0]['literal_historical_proofs']
        raw=Path(native['path']).read_bytes()
        require(digest(raw)==native['sha256']==p['source_original_sha256'] and Path(p['upload_path']).read_bytes()==raw, 'Native/upload exact bytes differ')
        with Image.open(BytesIO(raw)) as im:
            im.load();require(im.format=='PNG' and im.size==(1536,1024) and im.convert('RGBA').getchannel('A').getextrema()==(255,255) and not im.getexif() and not im.info.get('xmp') and not im.info.get('XML:com.adobe.xmp'), 'Native opaque full-size PNG contract differs')
        found=False
        require(isinstance(proofs,list) and proofs, 'Literal retained metadata proof absent')
        for proof in proofs:
            rawproof=Path(proof['file']).read_bytes(); hh=proof.get('file_sha256',proof.get('file_sha256_actual'))
            require(digest(rawproof)==hh, 'Historical proof changed')
            obj=pointer_object(rawproof,proof['pointer']);require(isinstance(obj,dict), 'Historical pointer must resolve to object')
            if 'fields' in proof:
                require(all(k in obj and obj[k]==value for k,value in proof['fields'].items()), 'Synthetic/nonliteral historical fields rejected')
            if 'literal_object_canonical_SHA256' in proof:
                require(digest(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())==proof['literal_object_canonical_SHA256'], 'Literal object projection differs')
            owner=(obj.get('media_id')==p['source_media_id'] and obj.get('target_item_id')==p['source_item_id'] and obj.get('original_sha256')==p['source_original_sha256'] and obj.get('state')=='published' and obj.get('actual_owner_original_sha_witness') is True)
            event=(obj.get('published_event_media_id')==p['source_media_id'] and obj.get('item_id')==p['source_item_id'] and obj.get('master_sha256')==p['source_original_sha256'] and obj.get('event_type')==obj.get('quick_status')=='published' and obj.get('current_step')=='completed' and obj.get('processing_status')=='approved')
            registered=(obj.get('id',obj.get('media_id'))==p['source_media_id'] and obj.get('sha256',obj.get('original_sha256'))==p['source_original_sha256'] and p['source_item_id'] in [obj.get(k) for k in ('catalogue_item_id','original_target_catalogue_item_id','original_target','target_item_id')] and obj.get('rights_basis')=='generated' and obj.get('rights_confirmed') is True and obj.get('original_registered') is True and obj.get('processing_status')=='approved' and all(obj.get(k) is None for k in ('hidden_at','withdrawn_at','objects_deleted_at')))
            found |= owner or event or registered
        require(found, 'Literal source item/media/native SHA relation not established')

def preserve_old_items(baseline, current, new_ids, locale):
    old = {r['id']:r for r in baseline['items_ru' if locale == 'ru' else 'items']}
    actual = {r['id']:r for r in current}; new_ids = set(new_ids)
    require(len(actual) == len(current) and not set(old)&new_ids
            and set(actual) == set(old)|new_ids, 'Public UUID addition/removal/duplication differs')
    require(all(actual[k] == value for k,value in old.items()), 'Old fields/timestamps/media changed')

def series_projection(row):
    return {**{k:row[k] for k in SERIES_FIELDS},
            'public_logo_present':bool(row['logo_url']) if 'logo_url' in row else row['public_logo_present']}
def preserve_old_series(baseline, current):
    old = {r['id']:series_projection(r) for r in baseline}
    actual = {r['id']:series_projection(r) for r in current}
    require(len(actual) == len(current) and actual == old, 'Old series metadata/membership changed')
def generic_maker_scope(baseline, current):
    old = {r['id'] for r in baseline['generic_manufacturer_listing']}
    require(len(current) == len({r['id'] for r in current})
            and {r['id'] for r in current} == old|{MAKER}, 'Generic maker listing differs')
    # Known direct-maker census and generic listing are distinct dynamic projections.

def configure_actual_binding(binding, binding_sha256):
    """Runtime identity is bound by a root-reviewed external receipt, not code cycles."""
    global MAKER, BASELINE_SHA256, FINAL_BINDING_SHA256
    require(FINAL_INPUTS_BOUND is True and FINAL_CAPTURE_IMPLEMENTED is True, 'Final actual inputs/adapter not reviewed; no HTTP permitted')
    require(binding.get('schema')=='NG_ROOT_REVIEWED_ACTUAL_CAPTURE_BINDING_V1' and binding.get('status')=='ROOT_REVIEWED_ACTUAL_INPUTS_READY', 'Root actual binding receipt absent')
    require(binding.get('fresh_after_icv') is True and binding['baseline_sha256'] != PROVISIONAL_BASELINE_SHA256, 'Fresh postICV NG baseline required; provisional3392 rejected')
    require(re.fullmatch('[0-9a-f]{64}',binding_sha256) and re.fullmatch('[0-9a-f]{64}',binding['baseline_sha256']), 'Binding/baseline SHA invalid')
    require(re.fullmatch(r'[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}',binding['manufacturer_id']), 'Actual manufacturer UUID invalid')
    MAKER=binding['manufacturer_id'];BASELINE_SHA256=binding['baseline_sha256'];FINAL_BINDING_SHA256=binding_sha256

def final_input_gate():
    require(FINAL_INPUTS_BOUND is True and FINAL_CAPTURE_IMPLEMENTED is True and isinstance(MAKER,str) and isinstance(BASELINE_SHA256,str), 'Actual NG framework/baseline/maker is unbound; no HTTP permitted')
    require(isinstance(FINAL_BINDING_SHA256,str) and re.fullmatch('[0-9a-f]{64}',FINAL_BINDING_SHA256), 'Root actual input binding pin missing')

def verify():
    final_input_gate()
    raise VerificationFailure('Use the separately root-reviewed GET-only capture adapter')
if __name__ == '__main__': verify()
