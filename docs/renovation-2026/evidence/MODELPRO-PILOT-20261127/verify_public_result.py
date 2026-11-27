#!/usr/bin/env python3
"""ModelPro: pure final-verification guards; final HTTP is UNBOUND.

This framework never performs network requests. The root-owned final capture must
call these guards with sealed actual inputs, then compare complete RU/EN public
projections and decode just-in-time derivative grants. Counts are derived, not
inferred from the historical 284 research groups or the current scope proposal.
"""
from __future__ import annotations
import hashlib, importlib.util, json, re
from pathlib import Path

WORK = Path(__file__).resolve().parent
MAKER = '590714d5-2e5b-45be-b2f5-4a65e12bfd8c'
BASELINE_SHA256 = '6add011da0220f366f755ba6fd6a561397f00e0ed2ae14afdb2f41cdffdab5a8'
PUBLIC_HELPER_SHA256 = 'e66227790db54762f4e9aa57c6ca6745b9c60bf2a1c6f49f85fc53cb49d44e01'
FINAL_INPUTS_BOUND = False
FINAL_CAPTURE_IMPLEMENTED = False
FINAL_BINDING_SHA256 = None
OWNER_FIELDS = ('manufacturer_id','name','display_name_ru','display_name_en','description_ru','description_en','brand_id','scale_id','series_id','article_number','issue_number','prototype_model','colour_name','prototype_production_years','prototype_production_years_source','release_date','aliases','display_order','editorial_state')
SERIES_FIELDS = ('id','manufacturer_id','name','created_at','updated_at','description','display_name','release_state','catalogue_completeness','expected_item_count','release_start','release_end','release_date_precision','logo_source_url','logo_attribution')
SOURCE_IDS = set(['modelpro-0001.mp', 'modelpro-0001mp', 'modelpro-0002mp', 'modelpro-0003mp', 'modelpro-0004mp', 'modelpro-0005mp', 'modelpro-0006mp', 'modelpro-0007mp', 'modelpro-0008mp', 'modelpro-0010mp', 'modelpro-0011mp', 'modelpro-0013mp', 'modelpro-0014mp', 'modelpro-0016mp', 'modelpro-0017mp', 'modelpro-0018mp', 'modelpro-0019mp', 'modelpro-0020mp', 'modelpro-0021mp', 'modelpro-0022mp', 'modelpro-0023mp', 'modelpro-0024mp', 'modelpro-0025mp', 'modelpro-0026mp', 'modelpro-0027mp', 'modelpro-0028mp', 'modelpro-0029mp', 'modelpro-0030mp', 'modelpro-0031mp', 'modelpro-0032mp', 'modelpro-0033mp', 'modelpro-0034mp', 'modelpro-0035mp', 'modelpro-0036mp', 'modelpro-0037mp', 'modelpro-0038mp', 'modelpro-0039mp', 'modelpro-0040mp', 'modelpro-0041mp', 'modelpro-0042mp', 'modelpro-0043mp', 'modelpro-0044mp', 'modelpro-0045mp', 'modelpro-0046mp', 'modelpro-0047mp', 'modelpro-0048mp', 'modelpro-0049mp', 'modelpro-0050mp', 'modelpro-0051mp', 'modelpro-0052mp', 'modelpro-0053mp', 'modelpro-0054mp', 'modelpro-0055mp', 'modelpro-0056mp', 'modelpro-0057mp', 'modelpro-0058mp', 'modelpro-0060mp', 'modelpro-0061mp', 'modelpro-0062mp', 'modelpro-0063mp', 'modelpro-0064mp', 'modelpro-0065mp', 'modelpro-0066mp', 'modelpro-0067mp', 'modelpro-0068mp', 'modelpro-0069mp', 'modelpro-0070mp', 'modelpro-0071mp', 'modelpro-0072mp', 'modelpro-0073mp', 'modelpro-0074mp', 'modelpro-0075mp', 'modelpro-0076mp', 'modelpro-0077mp', 'modelpro-0078mp', 'modelpro-0079mp', 'modelpro-0080mp', 'modelpro-0081mp', 'modelpro-0082mp', 'modelpro-0083mp', 'modelpro-0084mp', 'modelpro-0086mp', 'modelpro-0087mp', 'modelpro-0088mp', 'modelpro-0089mp', 'modelpro-0090mp', 'modelpro-0091mp', 'modelpro-0092mp', 'modelpro-0093mp', 'modelpro-0094mp', 'modelpro-0095mp', 'modelpro-0096mp', 'modelpro-0097mp', 'modelpro-0100mp', 'modelpro-0100mp-2', 'modelpro-0101mp', 'modelpro-0102mp', 'modelpro-0103mp', 'modelpro-0104mp', 'modelpro-0105.1mp', 'modelpro-0105mp', 'modelpro-0106mp', 'modelpro-0107mp', 'modelpro-0108mp', 'modelpro-0109mp', 'modelpro-0110mp', 'modelpro-0111mp', 'modelpro-0112mp', 'modelpro-0113mp', 'modelpro-0114mp', 'modelpro-0115mp', 'modelpro-0116mp', 'modelpro-0117mp', 'modelpro-0118mp', 'modelpro-0119mp', 'modelpro-0120mp', 'modelpro-0121mp', 'modelpro-0122mp', 'modelpro-0123mp', 'modelpro-0124mp', 'modelpro-0125mp', 'modelpro-0126mp', 'modelpro-0127mp', 'modelpro-0128mp', 'modelpro-0129mp', 'modelpro-0130mp', 'modelpro-0131mp', 'modelpro-0132mp', 'modelpro-0133mp', 'modelpro-0134mp', 'modelpro-0135mp', 'modelpro-0136mp', 'modelpro-0137mp', 'modelpro-0138mp', 'modelpro-0139mp', 'modelpro-0140mp', 'modelpro-0141mp', 'modelpro-0142mp', 'modelpro-0143mp', 'modelpro-0144mp', 'modelpro-0145mp', 'modelpro-0147mp', 'modelpro-0148mp', 'modelpro-0149mp', 'modelpro-0150mp', 'modelpro-0151mp', 'modelpro-0152mp', 'modelpro-0153mp', 'modelpro-0154mp', 'modelpro-0155mp', 'modelpro-0156mp', 'modelpro-0157mp', 'modelpro-0158mp', 'modelpro-0160mp', 'modelpro-0161mp', 'modelpro-0162mp', 'modelpro-0163mp', 'modelpro-0164mp', 'modelpro-0165mp', 'modelpro-0166mp', 'modelpro-0167mp', 'modelpro-0168mp', 'modelpro-0169mp', 'modelpro-0170mp', 'modelpro-0171mp', 'modelpro-0172mp', 'modelpro-0173mp', 'modelpro-0174mp', 'modelpro-0175mp', 'modelpro-0176mp', 'modelpro-0177mp', 'modelpro-0178mp', 'modelpro-0179mp', 'modelpro-0180mp', 'modelpro-0181mp', 'modelpro-0182mp', 'modelpro-0183mp', 'modelpro-0184mp', 'modelpro-0185mp', 'modelpro-0186mp', 'modelpro-0187mp', 'modelpro-0188mp', 'modelpro-0189mp', 'modelpro-0190mp', 'modelpro-0191mp', 'modelpro-0192mp', 'modelpro-0193mp', 'modelpro-0194mp', 'modelpro-0195mp', 'modelpro-0196mp', 'modelpro-0197mp', 'modelpro-0198mp', 'modelpro-0199mp', 'modelpro-0200mp', 'modelpro-0201mp', 'modelpro-0202mp', 'modelpro-0203mp', 'modelpro-0204mp', 'modelpro-0205mp', 'modelpro-0206mp', 'modelpro-0207mp', 'modelpro-0208mp', 'modelpro-0209mp', 'modelpro-0210mp', 'modelpro-0211mp', 'modelpro-0212mp', 'modelpro-0213mp', 'modelpro-0215mp', 'modelpro-0217mp', 'modelpro-0218mp', 'modelpro-0219mp', 'modelpro-0220mp', 'modelpro-0221mp', 'modelpro-0222mp', 'modelpro-0223mp', 'modelpro-0224mp', 'modelpro-0225mp', 'modelpro-0226mp', 'modelpro-0227mp', 'modelpro-0228mp', 'modelpro-0229mp', 'modelpro-0230mp', 'modelpro-0231mp', 'modelpro-0232mp', 'modelpro-0233mp', 'modelpro-0234mp', 'modelpro-0235mp', 'modelpro-0237mp', 'modelpro-0238mp', 'modelpro-0239mp', 'modelpro-0240mp', 'modelpro-0241mp', 'modelpro-0242mp', 'modelpro-0243mp', 'modelpro-0244mp', 'modelpro-0245mp', 'modelpro-0246mp', 'modelpro-0247mp', 'modelpro-0248mp', 'modelpro-0249mp', 'modelpro-0250mp', 'modelpro-0251mp', 'modelpro-0252mp', 'modelpro-0253mp', 'modelpro-0254mp', 'modelpro-0255mp', 'modelpro-0256mp', 'modelpro-0257mp', 'modelpro-0258mp', 'modelpro-0259mp', 'modelpro-0260mp', 'modelpro-0261mp', 'modelpro-0262mp', 'modelpro-0263mp', 'modelpro-0264mp', 'modelpro-0265mp', 'modelpro-0266mp', 'modelpro-0267mp', 'modelpro-0268mp', 'modelpro-0269mp', 'modelpro-0270mp', 'modelpro-0271mp', 'modelpro-0272mp', 'modelpro-0273mp', 'modelpro-0274mp', 'modelpro-0275mp', 'modelpro-0276mp', 'modelpro-0277mp', 'modelpro-0279mp', 'modelpro-0280mp', 'modelpro-0281mp', 'modelpro-0282mp', 'modelpro-0283mp', 'modelpro-0284mp', 'modelpro-0285mp', 'modelpro-0286mp', 'modelpro-0287mp', 'modelpro-0288mp', 'modelpro-0289mp', 'modelpro-0290mp', 'modelpro-0291mp', 'modelpro-0292mp', 'modelpro-0293mp', 'modelpro-0294mp'])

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
    require(disposition['source_rows'] == 284 and set(disposition['source_to_cards']) == SOURCE_IDS,
            'Original284 source coverage differs')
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
    # Known direct makers (25 here) are checked individually; listing (16 here)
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
