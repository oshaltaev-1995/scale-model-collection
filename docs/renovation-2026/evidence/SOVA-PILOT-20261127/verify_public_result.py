#!/usr/bin/env python3
"""SOVA: pure final-verification guards; final HTTP is UNBOUND.

This framework never performs network requests. The root-owned final capture must
call these guards with sealed actual inputs, then compare complete RU/EN public
projections and decode just-in-time derivative grants. Counts are derived, not
inferred from the historical 82 research groups or the current scope proposal.
"""
from __future__ import annotations
import hashlib, importlib.util, json, re
from pathlib import Path

WORK = Path(__file__).resolve().parent
MAKER = '06e08179-3f21-4227-85b6-64bb3c590e08'
BASELINE_SHA256 = '82ecec36208f5afefcff17795ef2d75ac61a4c8d66ca50fb06a9798386d2dcf5'
PUBLIC_HELPER_SHA256 = 'e66227790db54762f4e9aa57c6ca6745b9c60bf2a1c6f49f85fc53cb49d44e01'
FINAL_INPUTS_BOUND = False
FINAL_CAPTURE_IMPLEMENTED = False
FINAL_BINDING_SHA256 = None
OWNER_FIELDS = ('manufacturer_id','name','display_name_ru','display_name_en','description_ru','description_en','brand_id','scale_id','series_id','article_number','issue_number','prototype_model','colour_name','prototype_production_years','prototype_production_years_source','release_date','aliases','display_order','editorial_state')
SERIES_FIELDS = ('id','manufacturer_id','name','created_at','updated_at','description','display_name','release_state','catalogue_completeness','expected_item_count','release_start','release_end','release_date_precision','logo_source_url','logo_attribution')
SOURCE_IDS = set(['SOVA-C-7477075979E7', 'SOVA-C-3D6E6EFC4F25', 'SOVA-C-B2E3A8596455', 'SOVA-C-0561D99EA241', 'SOVA-C-31422B1DFB6E', 'SOVA-C-FD0B3C420338', 'SOVA-C-35E51BC35B60', 'SOVA-C-BF1D2992423E', 'SOVA-C-9DB4ACC4680B', 'SOVA-C-3EA034C094DF', 'SOVA-C-2C16CFB96AB0', 'SOVA-C-8CEE25E277BB', 'SOVA-C-06357EEB825B', 'SOVA-C-D2107773DB25', 'SOVA-C-2457E2ADC385', 'SOVA-C-2F872736FECD', 'SOVA-C-7AEF9047B667', 'SOVA-C-1590587D7B82', 'SOVA-C-3FE0A2479C29', 'SOVA-C-F8CC626E1102', 'SOVA-C-97377618B527', 'SOVA-C-F86E5681CD8D', 'SOVA-C-7D66547A8965', 'SOVA-C-0774C785D49A', 'SOVA-C-57C42C5DC23E', 'SOVA-C-77C4F892B886', 'SOVA-C-7276A67BE8A0', 'SOVA-C-342B67C4DCA9', 'SOVA-C-917E663906B2', 'SOVA-C-94770943346E', 'SOVA-C-857BAC355F55', 'SOVA-C-4DE49B5A93EA', 'SOVA-C-7C199DEED390', 'SOVA-C-E049620B1721', 'SOVA-C-FBBD8F1A77F5', 'SOVA-C-4D258EB99A2D', 'SOVA-C-B85C1C644F61', 'SOVA-C-5031243E0227', 'SOVA-C-F117F3F51AE3', 'SOVA-C-F80D356574EA', 'SOVA-C-731ED0183A9C', 'SOVA-C-709546F8B04E', 'SOVA-C-5760985B42D1', 'SOVA-C-D6A4C586AA70', 'SOVA-C-02C7503B28D1', 'SOVA-C-B5C92857CEF7', 'SOVA-C-0E87D6F37A4A', 'SOVA-C-C467A8300C47', 'SOVA-C-EA0F9E7FA3F5', 'SOVA-C-1366DFEFE687', 'SOVA-C-3D190F694EDE', 'SOVA-C-8A50CD3A3FC8', 'SOVA-C-876877D2F313', 'SOVA-C-4B058327CE54', 'SOVA-C-DA46848A0C6B', 'SOVA-C-DBE125715B6E', 'SOVA-C-81ACC16776C9', 'SOVA-C-DCC65384B3E1', 'SOVA-C-D5541DF394FC', 'SOVA-C-2FFFF8C77C7F', 'SOVA-C-7F55EBD4C569', 'SOVA-C-E28C19242FEF', 'SOVA-C-A755AF953593', 'SOVA-C-88684F818C19', 'SOVA-C-8847EB600877', 'SOVA-C-93FD048EDFCA', 'SOVA-C-0D2F0A565BE0', 'SOVA-C-22634957F681', 'SOVA-C-FD58B84ABCF5', 'SOVA-C-DB08982CA20B', 'SOVA-C-B3E9BAE0949A', 'SOVA-C-41E1E2264026', 'SOVA-C-30D9E08C8D05', 'SOVA-C-49B2CDB387A2', 'SOVA-C-768782FCB400', 'SOVA-C-E0ACF29C45D7', 'SOVA-C-87A24265DB0C', 'SOVA-C-7C78D8E89BBF', 'SOVA-C-61AA9D74A4F2', 'SOVA-C-439CB541FBEF', 'SOVA-C-8897F7649077', 'SOVA-C-85863167BB35'])

class VerificationFailure(RuntimeError): pass
def digest(raw): return hashlib.sha256(raw).hexdigest()
def require(ok, label):
    if not ok: raise VerificationFailure(label)
def reviewed_public_helpers():
    """Import definitions only; importing this helper performs no HTTP."""
    path = WORK.parent / 'aist-pilot-20261127/verify_public_result.py'
    require(digest(path.read_bytes()) == PUBLIC_HELPER_SHA256, 'Reviewed helper changed')
    spec = importlib.util.spec_from_file_location('kim_reviewed_transport', path)
    h = importlib.util.module_from_spec(spec); spec.loader.exec_module(h)
    return h

def source_scope(plan, disposition, baseline):
    require(plan['status'].startswith('SEALED_'), 'Final fields not sealed')
    rows = {r['candidate_id']: r['fields'] for r in plan['rows']}
    require(rows and len(rows) == len(plan['rows']), 'Empty/duplicate final candidate')
    require(disposition['source_rows'] == 82 and set(disposition['source_to_cards']) == SOURCE_IDS,
            'Original82 source coverage differs')
    approved = disposition['approved_candidate_ids']; held = disposition['hold_source_ids']
    require(len(approved) == len(set(approved)) and set(approved) == set(rows), 'Approved card set differs')
    require(len(held) == len(set(held)) and set(held) <= SOURCE_IDS, 'Invalid/duplicate held source')
    mapped = set()
    for source_id, targets in disposition['source_to_cards'].items():
        require(isinstance(targets, list) and len(targets) == len(set(targets)) and set(targets) <= set(rows),
                'Invalid source-to-card relation')
        require(bool(targets) == (source_id not in held), 'Held source creates card or source is unexplained')
        mapped.update(targets)
    require(mapped == set(rows), 'Derived card lacks original source relation')
    # One source may support multiple body configurations; several sources may
    # support one card. Neither relation is a factory SKU or colour cross-product.
    brands = {r['id'] for r in baseline['brands']}; scales = {r['id'] for r in baseline['scales']}
    for fields in rows.values():
        require(set(OWNER_FIELDS) <= set(fields) and fields['manufacturer_id'] == MAKER,
                'Missing Owner fields/wrong manufacturer')
        require(all(fields[k] is None for k in ('series_id','issue_number','article_number','release_date','prototype_production_years','prototype_production_years_source')), 'Unapproved series/numbering/article/date/years')
        require(fields['brand_id'] is None or fields['brand_id'] in brands, 'Unknown brand UUID')
        require(fields['scale_id'] in scales, 'Unknown scale UUID')
        require(fields['display_order'] == 0 and fields['editorial_state'] == 'published'
                and isinstance(fields['aliases'], list), 'Unapproved order/state/alias type')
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
    planned = {r['candidate_id']:r for r in approved}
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
    require(len({r['media_id'] for r in actual.values()}) == len(actual), 'Repeated target media UUID')
    return set(mapping) - set(planned)

def native_original_scope(approved, trace_rows):
    """Validate exact existing PNGs and their hashed historical JSON pointers."""
    from io import BytesIO
    from PIL import Image
    for p in approved:
        matches = [r for r in trace_rows if r['source_item_id'] == p['source_item_id']
                   and r['source_media_id'] == p['source_media_id']]
        require(len(matches) == 1, 'Unique native lineage missing')
        t = matches[0]; native = t['canonical_native']; raw = Path(native['path']).read_bytes()
        require(digest(raw) == native['sha256'] == p['source_original_sha256']
                and Path(p['upload_path']).read_bytes() == raw, 'Native/upload exact bytes differ')
        with Image.open(BytesIO(raw)) as im:
            im.load(); require(im.format == 'PNG' and im.size == (1536,1024)
                and im.convert('RGBA').getchannel('A').getextrema() == (255,255)
                and not im.getexif() and not im.info.get('xmp') and not im.info.get('XML:com.adobe.xmp'),
                'Native full-size opaque PNG technical contract differs')
        found = False
        for proof in t['historical_metadata_evidence']:
            rawproof = Path(proof['file']).read_bytes()
            require(digest(rawproof) == proof['file_sha256'], 'Historical proof changed')
            obj = json.loads(rawproof)
            pointer = proof['pointer']
            require(isinstance(pointer,str) and (pointer == '' or pointer.startswith('/')), 'Invalid historical JSON pointer')
            for part in (pointer[1:].split('/') if pointer else []):
                part = part.replace('~1','/').replace('~0','~')
                obj = obj[int(part)] if isinstance(obj,list) else obj[part]
            require(all(obj[k] == value for k,value in proof['fields'].items()), 'Historical pointer fields differ')
            kind = proof.get('proof_kind')
            if kind == 'RETAINED_COMPLETED_OWNER_UI_ORIGINAL_SHA_WITNESS_TO_CURRENT_MEDIA_UUID':
                relation = (obj.get('media_id') == p['source_media_id']
                            and obj.get('target_item_id') == p['source_item_id']
                            and obj.get('original_sha256') == p['source_original_sha256']
                            and obj.get('state') == 'published'
                            and obj.get('actual_owner_original_sha_witness') is True)
            elif kind == 'HISTORICAL_GUARDED_FACTORY_PUBLISHED_EVENT_MASTER_SHA_TO_CURRENT_MEDIA_UUID':
                relation = (obj.get('published_event_media_id') == p['source_media_id']
                            and obj.get('item_id') == p['source_item_id']
                            and obj.get('master_sha256') == p['source_original_sha256']
                            and obj.get('event_type') == obj.get('quick_status') == 'published'
                            and obj.get('current_step') == 'completed'
                            and obj.get('processing_status') == 'approved')
            elif kind in (None, 'RETAINED_RAW_REGISTERED_MEDIA_RECORD_TO_CURRENT_MEDIA_UUID'):
                relation = (obj.get('id',obj.get('media_id')) == p['source_media_id']
                            and obj.get('sha256',obj.get('original_sha256')) == p['source_original_sha256']
                            and p['source_item_id'] in [obj.get(k) for k in
                                 ('catalogue_item_id','original_target_catalogue_item_id','original_target')])
                if kind == 'RETAINED_RAW_REGISTERED_MEDIA_RECORD_TO_CURRENT_MEDIA_UUID':
                    relation &= (obj.get('original_registered') is True
                                 and obj.get('processing_status') == 'approved'
                                 and obj.get('rights_basis') == 'generated'
                                 and obj.get('rights_confirmed') is True
                                 and all(k in obj and obj[k] is None for k in
                                         ('hidden_at','withdrawn_at','objects_deleted_at')))
            else:
                relation = False
            found |= relation
        require(found, 'Historical source item/media/original SHA relation not established')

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
    # Known direct makers (24 here) are checked individually; listing (15 here)
    # is a distinct public projection and is never treated as that direct census.

def final_input_gate():
    require(FINAL_INPUTS_BOUND is True and FINAL_CAPTURE_IMPLEMENTED is True,
            'Final actual binding/public capture adapter unavailable; no HTTP permitted')
    require(isinstance(FINAL_BINDING_SHA256,str) and re.fullmatch('[0-9a-f]{64}',FINAL_BINDING_SHA256),
            'Actual final input pin missing')
def verify():
    final_input_gate()
    raise VerificationFailure('Final root-reviewed HTTP adapter not implemented; no HTTP performed')
if __name__ == '__main__': verify()
