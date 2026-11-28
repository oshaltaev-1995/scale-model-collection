#!/usr/bin/env python3
"""Vector Models: pure final-verification guards; final HTTP is UNBOUND.

This framework never performs network requests. The root-owned final capture must
call these guards with sealed actual inputs, then compare complete RU/EN public
projections and decode just-in-time derivative grants. Counts are derived, not
inferred from the historical 325 research groups or the current scope proposal.
"""
from __future__ import annotations
import hashlib, importlib.util, json, re
from pathlib import Path

WORK = Path(__file__).resolve().parent
MAKER = '040596c4-a10c-43c5-82b8-71d4a60ad344'
BASELINE_SHA256 = '84a3881857e8b360d6c28b39fd70f9acb7bb085a2dd237265d62ef47140b9df7'
PUBLIC_HELPER_SHA256 = 'e66227790db54762f4e9aa57c6ca6745b9c60bf2a1c6f49f85fc53cb49d44e01'
FINAL_INPUTS_BOUND = False
FINAL_CAPTURE_IMPLEMENTED = False
FINAL_BINDING_SHA256 = None
OWNER_FIELDS = ('manufacturer_id','name','display_name_ru','display_name_en','description_ru','description_en','brand_id','scale_id','series_id','article_number','issue_number','prototype_model','colour_name','prototype_production_years','prototype_production_years_source','release_date','aliases','display_order','editorial_state')
SERIES_FIELDS = ('id','manufacturer_id','name','created_at','updated_at','description','display_name','release_state','catalogue_completeness','expected_item_count','release_start','release_end','release_date_precision','logo_source_url','logo_attribution')
SOURCE_IDS = set(['VM-CAND-0001', 'VM-CAND-0002', 'VM-CAND-0003', 'VM-CAND-0004', 'VM-CAND-0005', 'VM-CAND-0006', 'VM-CAND-0007', 'VM-CAND-0008', 'VM-CAND-0009', 'VM-CAND-0010', 'VM-CAND-0011', 'VM-CAND-0012', 'VM-CAND-0013', 'VM-CAND-0014', 'VM-CAND-0015', 'VM-CAND-0016', 'VM-CAND-0017', 'VM-CAND-0018', 'VM-CAND-0019', 'VM-CAND-0020', 'VM-CAND-0021', 'VM-CAND-0022', 'VM-CAND-0023', 'VM-CAND-0024', 'VM-CAND-0025', 'VM-CAND-0026', 'VM-CAND-0027', 'VM-CAND-0028', 'VM-CAND-0029', 'VM-CAND-0030', 'VM-CAND-0031', 'VM-CAND-0032', 'VM-CAND-0033', 'VM-CAND-0034', 'VM-CAND-0035', 'VM-CAND-0036', 'VM-CAND-0037', 'VM-CAND-0038', 'VM-CAND-0039', 'VM-CAND-0040', 'VM-CAND-0041', 'VM-CAND-0042', 'VM-CAND-0043', 'VM-CAND-0044', 'VM-CAND-0045', 'VM-CAND-0046', 'VM-CAND-0047', 'VM-CAND-0048', 'VM-CAND-0049', 'VM-CAND-0050', 'VM-CAND-0051', 'VM-CAND-0052', 'VM-CAND-0053', 'VM-CAND-0054', 'VM-CAND-0055', 'VM-CAND-0056', 'VM-CAND-0057', 'VM-CAND-0058', 'VM-CAND-0059', 'VM-CAND-0060', 'VM-CAND-0061', 'VM-CAND-0062', 'VM-CAND-0063', 'VM-CAND-0064', 'VM-CAND-0065', 'VM-CAND-0066', 'VM-CAND-0067', 'VM-CAND-0068', 'VM-CAND-0069', 'VM-CAND-0070', 'VM-CAND-0071', 'VM-CAND-0072', 'VM-CAND-0073', 'VM-CAND-0074', 'VM-CAND-0075', 'VM-CAND-0076', 'VM-CAND-0077', 'VM-CAND-0078', 'VM-CAND-0079', 'VM-CAND-0080', 'VM-CAND-0081', 'VM-CAND-0082', 'VM-CAND-0083', 'VM-CAND-0084', 'VM-CAND-0085', 'VM-CAND-0086', 'VM-CAND-0087', 'VM-CAND-0088', 'VM-CAND-0089', 'VM-CAND-0090', 'VM-CAND-0091', 'VM-CAND-0092', 'VM-CAND-0093', 'VM-CAND-0094', 'VM-CAND-0095', 'VM-CAND-0096', 'VM-CAND-0097', 'VM-CAND-0098', 'VM-CAND-0099', 'VM-CAND-0100', 'VM-CAND-0101', 'VM-CAND-0102', 'VM-CAND-0103', 'VM-CAND-0104', 'VM-CAND-0105', 'VM-CAND-0106', 'VM-CAND-0107', 'VM-CAND-0108', 'VM-CAND-0109', 'VM-CAND-0110', 'VM-CAND-0111', 'VM-CAND-0112', 'VM-CAND-0113', 'VM-CAND-0114', 'VM-CAND-0115', 'VM-CAND-0116', 'VM-CAND-0117', 'VM-CAND-0118', 'VM-CAND-0119', 'VM-CAND-0120', 'VM-CAND-0121', 'VM-CAND-0122', 'VM-CAND-0123', 'VM-CAND-0124', 'VM-CAND-0125', 'VM-CAND-0126', 'VM-CAND-0127', 'VM-CAND-0128', 'VM-CAND-0129', 'VM-CAND-0130', 'VM-CAND-0131', 'VM-CAND-0132', 'VM-CAND-0133', 'VM-CAND-0134', 'VM-CAND-0135', 'VM-CAND-0136', 'VM-CAND-0137', 'VM-CAND-0138', 'VM-CAND-0139', 'VM-CAND-0140', 'VM-CAND-0141', 'VM-CAND-0142', 'VM-CAND-0143', 'VM-CAND-0144', 'VM-CAND-0145', 'VM-CAND-0146', 'VM-CAND-0147', 'VM-CAND-0148', 'VM-CAND-0149', 'VM-CAND-0150', 'VM-CAND-0151', 'VM-CAND-0152', 'VM-CAND-0153', 'VM-CAND-0154', 'VM-CAND-0155', 'VM-CAND-0156', 'VM-CAND-0157', 'VM-CAND-0158', 'VM-CAND-0159', 'VM-CAND-0160', 'VM-CAND-0161', 'VM-CAND-0162', 'VM-CAND-0163', 'VM-CAND-0164', 'VM-CAND-0165', 'VM-CAND-0166', 'VM-CAND-0167', 'VM-CAND-0168', 'VM-CAND-0169', 'VM-CAND-0170', 'VM-CAND-0171', 'VM-CAND-0172', 'VM-CAND-0173', 'VM-CAND-0174', 'VM-CAND-0175', 'VM-CAND-0176', 'VM-CAND-0177', 'VM-CAND-0178', 'VM-CAND-0179', 'VM-CAND-0180', 'VM-CAND-0181', 'VM-CAND-0182', 'VM-CAND-0183', 'VM-CAND-0184', 'VM-CAND-0185', 'VM-CAND-0186', 'VM-CAND-0187', 'VM-CAND-0188', 'VM-CAND-0189', 'VM-CAND-0190', 'VM-CAND-0191', 'VM-CAND-0192', 'VM-CAND-0193', 'VM-CAND-0194', 'VM-CAND-0195', 'VM-CAND-0196', 'VM-CAND-0197', 'VM-CAND-0198', 'VM-CAND-0199', 'VM-CAND-0200', 'VM-CAND-0201', 'VM-CAND-0202', 'VM-CAND-0203', 'VM-CAND-0204', 'VM-CAND-0205', 'VM-CAND-0206', 'VM-CAND-0207', 'VM-CAND-0208', 'VM-CAND-0209', 'VM-CAND-0210', 'VM-CAND-0211', 'VM-CAND-0212', 'VM-CAND-0213', 'VM-CAND-0214', 'VM-CAND-0215', 'VM-CAND-0216', 'VM-CAND-0217', 'VM-CAND-0218', 'VM-CAND-0219', 'VM-CAND-0220', 'VM-CAND-0221', 'VM-CAND-0222', 'VM-CAND-0223', 'VM-CAND-0224', 'VM-CAND-0225', 'VM-CAND-0226', 'VM-CAND-0227', 'VM-CAND-0228', 'VM-CAND-0229', 'VM-CAND-0230', 'VM-CAND-0231', 'VM-CAND-0232', 'VM-CAND-0233', 'VM-CAND-0234', 'VM-CAND-0235', 'VM-CAND-0236', 'VM-CAND-0237', 'VM-CAND-0238', 'VM-CAND-0239', 'VM-CAND-0240', 'VM-CAND-0241', 'VM-CAND-0242', 'VM-CAND-0243', 'VM-CAND-0244', 'VM-CAND-0245', 'VM-CAND-0246', 'VM-CAND-0247', 'VM-CAND-0248', 'VM-CAND-0249', 'VM-CAND-0250', 'VM-CAND-0251', 'VM-CAND-0252', 'VM-CAND-0253', 'VM-CAND-0254', 'VM-CAND-0255', 'VM-CAND-0256', 'VM-CAND-0257', 'VM-CAND-0258', 'VM-CAND-0259', 'VM-CAND-0260', 'VM-CAND-0261', 'VM-CAND-0262', 'VM-CAND-0263', 'VM-CAND-0264', 'VM-CAND-0265', 'VM-CAND-0266', 'VM-CAND-0267', 'VM-CAND-0268', 'VM-CAND-0269', 'VM-CAND-0270', 'VM-CAND-0271', 'VM-CAND-0272', 'VM-CAND-0273', 'VM-CAND-0274', 'VM-CAND-0275', 'VM-CAND-0276', 'VM-CAND-0277', 'VM-CAND-0278', 'VM-CAND-0279', 'VM-CAND-0280', 'VM-CAND-0281', 'VM-CAND-0282', 'VM-CAND-0283', 'VM-CAND-0284', 'VM-CAND-0285', 'VM-CAND-0286', 'VM-CAND-0287', 'VM-CAND-0288', 'VM-CAND-0289', 'VM-CAND-0290', 'VM-CAND-0291', 'VM-CAND-0292', 'VM-CAND-0293', 'VM-CAND-0294', 'VM-CAND-0295', 'VM-CAND-0296', 'VM-CAND-0297', 'VM-CAND-0298', 'VM-CAND-0299', 'VM-CAND-0300', 'VM-CAND-0301', 'VM-CAND-0302', 'VM-CAND-0303', 'VM-CAND-0304', 'VM-CAND-0305', 'VM-CAND-0306', 'VM-CAND-0307', 'VM-CAND-0308', 'VM-CAND-0309', 'VM-CAND-0310', 'VM-CAND-0311', 'VM-CAND-0312', 'VM-CAND-0313', 'VM-CAND-0314', 'VM-CAND-0315', 'VM-CAND-0316', 'VM-CAND-0317', 'VM-CAND-0318', 'VM-CAND-0319', 'VM-CAND-0320', 'VM-CAND-0321', 'VM-CAND-0322', 'VM-CAND-0323', 'VM-CAND-0324', 'VM-CAND-0325'])

class VerificationFailure(RuntimeError): pass
def digest(raw): return hashlib.sha256(raw).hexdigest()
def require(ok, label):
    if not ok: raise VerificationFailure(label)
def reviewed_public_helpers():
    """Import definitions only; importing this helper performs no HTTP."""
    path = WORK.parent / 'aist-pilot-20261127/verify_public_result.py'
    require(digest(path.read_bytes()) == PUBLIC_HELPER_SHA256, 'Reviewed helper changed')
    spec = importlib.util.spec_from_file_location('vector_reviewed_transport', path)
    h = importlib.util.module_from_spec(spec); spec.loader.exec_module(h)
    return h

def source_scope(plan, disposition, baseline):
    require(plan['status'].startswith('SEALED_'), 'Final fields not sealed')
    rows = {r['candidate_id']: r['fields'] for r in plan['rows']}
    require(rows and len(rows) == len(plan['rows']), 'Empty/duplicate final candidate')
    require(disposition['source_rows'] == 325 and set(disposition['source_to_cards']) == SOURCE_IDS,
            'Original325 source coverage differs')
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
    # Known direct makers (27 here) are checked individually; listing (18 here)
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
