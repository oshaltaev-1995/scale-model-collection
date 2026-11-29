#!/usr/bin/env python3
"""ELECON/AREK image-only verifier DRAFT; no actual final proof until ROOT binds final inputs. No HTTP on import; root enables sole gate after final pins.
Only reviewed anonymous public GET helpers are used. No production writes, auth or cookies.
"""
from __future__ import annotations
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import argparse
import hashlib
import importlib
import importlib.util
import json
import re
import sys
from uuid import UUID
from PIL import Image, ImageStat

FINAL_INPUTS_BOUND = True
W = next(p for p in Path(__file__).resolve().parents if (p / 'root-work-contract.json').is_file())
R = W.parents[1]
BASELINE_SHA = 'cf65a1184c24515a17edb5e20c9efe6cd75c415079bf13aadd2d8e805a89c3d4'
CONTRACT_SHA = '8b212f619a4309c0ba461c6ff189dbadb1e3d20c8fe270427cb270cfa7dbcbdb'
HELPER_SHA = 'd581d9f79cab8671f3f6b91e89f87e2dc718e2601c093bf8ee2daa18d2afa11b'
STANDARD_SHA = 'b171d79ba72e40b4f0a85ccccff3946feb7883127c4dd6e907f81d360b97edda'
STANDARD_SOURCE_SHA = 'e219b06dd364957a93bb0e1a30bcb6e3982359ea73d4c8688ed7230111bf0939'
ROOT_SUPPORT_SHA = '22058b330bdf3d6d4fcd46d5d21904f4416903cd640538d32d5bdbd963444b01'
CORE_SCOPE_SHA = 'feffa25c05d2c00fc55f5fd3380f65b4c2cba4d61dcde6959619cfa2b5f1f5ef'
CORE_DETAIL_SHA = '62abdbce1af7c4fceacd8aa25cba8dcc18d97cee9a995be7f80e47edb0827da3'
OUTSIDE_DETAIL_SHA = 'f1afeb7f1d8c1b28a14254d2c588ed8004ed297386e252966d458c76047935cb'
OUTSIDE_REVIEW_SHA = 'ef96e1848e3c687f25974f9ff37c094476e341bf4e1caeaa8a29cb4e31f04f3a'
OUTSIDE_SCOPE_SHA = '6a694d273ff84653ed3742c7ca9c7154e736e0724e17caeedff85e7f2f6da860'
ROOT_OUTSIDE20_SHA = '1bfbaab35e14310283d5495243d69de81922b84884878c79a8ccf6f04dec12bd'
FRAMING_SUPPLEMENTS_SHA = 'd97b05436f55860bce0e6bdbc8d6cb310c5d4bb04fe2b4b935ec810531e2dcd3'
REVOCATION_SHA = '497864178eab7ba53039b463e2d2f1ac7c26fd593dc4b5492d0a334b2751f0c6'
UNPUBLISHED_WITHDRAWAL_SHA = '3f545e1f780d4ca557ed9255051a37030cf59917a83b216d046e4250e98b5b13'
WITHDRAWN_MINIGRAD_UID = '30acfa20-dddd-4f90-9ca5-fbeaf913aab9'
MAKER = '326bba57-9a0b-41dc-b1df-e3e55907bc8f'
KINDS = {'new_generation', 'existing_registered_original'}
FINAL_LEDGER_STATUS = 'ALL_ACCEPTED_ASSETS_PUBLISHED_PENDING_FINAL_VERIFICATION'
SHA_RE = re.compile(r'[0-9a-f]{64}')


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def path(value):
    p = Path(value)
    return (p if p.is_absolute() else (R if p.parts and p.parts[0] in {'work', 'artifacts', 'docs', 'backend'} else W) / p).resolve()


def binary(value, pins):
    p = path(value['path']); raw = p.read_bytes(); pin = value['sha256']
    need(isinstance(pin, str) and SHA_RE.fullmatch(pin) and sha(raw) == pin, 'Pinned input differs: ' + p.name)
    need(str(p) not in pins or pins[str(p)] == pin, 'Conflicting input SHA')
    pins[str(p)] = pin
    return raw


def ref(value, pins):
    return json.loads(binary(value, pins))


def stable(pins):
    for name, pin in pins.items():
        need(sha(Path(name).read_bytes()) == pin, 'Code/input changed: ' + Path(name).name)


def ids(value):
    need(isinstance(value, list) and value and len(value) == len(set(value)), 'Nonempty unique UUID list required')
    for uid in value:
        need(isinstance(uid, str) and str(UUID(uid)) == uid, 'Canonical UUID required')
    return set(value)


def same_ref(left, right):
    return path(left['path']) == path(right['path']) and left['sha256'] == right['sha256']


def stamp(value):
    key = next((k for k in ('completed_at_utc', 'at_utc', 'sealed_at_utc', 'created_at_utc', 'completed_receipt_at_utc') if k in value), None)
    need(key is not None, 'Explicit timezone-aware chronology required')
    date = datetime.fromisoformat(value[key].replace('Z', '+00:00'))
    need(date.tzinfo is not None, 'Naive receipt date refused')
    return date


def pointer(value, literal):
    need(isinstance(literal, str) and (literal == '' or literal.startswith('/')), 'Literal RFC6901 pointer required')
    for token in ([] if literal == '' else literal[1:].split('/')):
        token = token.replace('~1', '/').replace('~0', '~')
        value = value[int(token)] if isinstance(value, list) else value[token]
    return value


def adoption(value, asset, kind, final_targets, pins, exact=False):
    doc = ref(value, pins)
    need(doc['status'] == 'ROOT_ACCEPTED_FOR_IMAGE_PUBLICATION' and doc['group_id'] == asset['group_id'], 'Exact ROOT adoption required')
    need(doc['asset_kind'] == kind and doc['sha256'] == asset['sha256'] and path(doc['native_path']) == path(asset['native_path']), 'ROOT native/kind tuple differs')
    need(all(doc[k] is True for k in ('root_FULL_viewed', 'factual_identity_accepted', 'visual_standard_accepted')), 'ROOT FULL factual/style acceptance required')
    scope = ids(doc['target_ids'])
    need(scope == final_targets if exact else scope <= final_targets, 'ROOT per-group target scope differs')
    return doc


def final_scope_adoption(value, asset, initial_doc, final_targets, pins, outside_refs, outside_scope, outside_detail):
    """Literal currently observed scope-only document; original native/style adoption stays separate."""
    doc = ref(value, pins); initial_targets = ids(initial_doc['target_ids'])
    need(doc['schema'] == 'ROOT_POSITIVE_SCOPE_ADOPTION'
         and doc['status'] == 'ROOT_ACCEPTED_ADDITIONAL_BASE_VEHICLE_TARGET'
         and doc['group_id'] == asset['group_id']
         and doc['native_sha256'] == doc['sha256'] == asset['sha256'],
         'Exact literal ROOT native/scope adoption required')
    need(ids(doc['target_ids']) == final_targets and ids(doc['initial_target_ids']) == initial_targets
         and ids(doc['additional_target_ids']) == final_targets - initial_targets
         and initial_targets < final_targets, 'Scope adoption original/final/additional partition differs')
    need(doc['ROOT_FULL_viewed'] is True and doc['factual_identity_accepted'] is True
         and isinstance(doc['factual_scope'], list) and doc['factual_scope']
         and all(isinstance(v, str) and v.strip() for v in doc['factual_scope'])
         and stamp(initial_doc) <= stamp(doc), 'Later ROOT FULL body/scope findings required')
    source_refs = doc.get('source_refs', [])
    need(isinstance(source_refs, list), 'Scope factual source list differs')
    for value in source_refs:
        binary(value, pins)
    if 'source_review_ref' in doc:
        binary(doc['source_review_ref'], pins)
    additional_source_reviews = doc.get('additional_source_reviews', [])
    need(isinstance(additional_source_reviews, list), 'Scope supplemental factual source list differs')
    for value in additional_source_reviews:
        binary(value, pins)
    need(source_refs or 'source_review_ref' in doc, 'Scope extension lacks pinned actual factual carrier')
    need(any(same_ref(doc['outside_review_ref'],v) for v in outside_refs), 'Scope review must be final101, one exact pinned chunk or the exact validated ROOT20 carrier')
    binary(doc['outside_review_ref'],pins)
    need(same_ref(doc['outside_candidate_scope'],outside_scope)
         and same_ref(doc['outside_before_detail'],outside_detail)
         and same_ref(doc['initial_native_adoption'],asset['root_adoption'])
         and doc['generation_calls']==0 and doc['new_pixel_transforms']==[],
         'Scope-only adoption must retain initial native and actual outside prepublication envelope')
    binary(doc['outside_candidate_scope'],pins); binary(doc['outside_before_detail'],pins)
    return doc


def operation_codes(operation):
    return [operation[k] for k in ('item_id', 'media_id', 'original_sha256',
                                   'selection_fingerprint', 'publication_fingerprint')]


def capture_tuple(row):
    need(isinstance(row, dict) and set(row) in ({'group_id','codes'}, {'group_id','codes','kind'})
         and isinstance(row['group_id'], str) and isinstance(row['codes'], list)
         and len(row['codes']) == 5 and all(isinstance(v,str) for v in row['codes']),
         'Actual normal-publication five-code Owner marker required')
    if 'kind' in row:
        need(row['kind'] == 'initial', 'Unobserved Owner replacement marker refused')
    return (row['group_id'], *row['codes'])


def bounded_actual_output_record(doc):
    """Seek only the explicitly captured actual output line; no whole-session hashing or scan."""
    source = Path(doc['source_log_path']).resolve()
    sessions = Path.home() / '.codex' / 'sessions'
    offset = doc['source_byte_offset']
    need(source.is_relative_to(sessions.resolve()) and source.suffix == '.jsonl'
         and type(offset) is int and offset >= 0, 'Bounded actual Codex output record path/offset required')
    with source.open('rb') as stream:
        if offset:
            stream.seek(offset - 1); need(stream.read(1) == b'\n', 'Captured source offset is not a JSONL line boundary')
        stream.seek(offset); raw = stream.readline(8 * 1024 * 1024 + 1)
    need(raw.endswith(b'\n') and len(raw) <= 8 * 1024 * 1024
         and sha(raw) == doc['source_record_sha256'], 'Exact bounded actual output record SHA differs')
    record = json.loads(raw); payload = record['payload']
    need(payload['type'] == 'function_call_output' and payload['call_id'] == doc['actual_tool_call_id']
         and record['timestamp'] == doc['actual_output_at_utc'], 'Actual output type/call/time differs from capture')
    blocks = payload['output']; need(isinstance(blocks, list), 'Actual output blocks required')
    parsed = []
    markers = [('ROOT_ACTUAL_OWNER_RECEIPTS_JSON=', False)]
    for block in blocks:
        if not isinstance(block, dict) or block.get('type') != 'input_text':
            continue
        text = block.get('text', '')
        hits = sorted((m.start(), marker, corrective) for marker, corrective in markers
                      for m in re.finditer(re.escape(marker), text))
        for start, marker, corrective in hits:
            rows, _ = json.JSONDecoder().raw_decode(text[start + len(marker):])
            need(isinstance(rows, list), 'Explicit actual Owner marker list required')
            for row in rows:
                capture_tuple(row)
                need(not corrective and 'prior_codes' not in row, 'No within-batch replacements are authorized')
                parsed.append(row)
    need(parsed, 'No exact actual Owner marker found in the pinned function_call_output')
    return parsed


def owner_capture_provenance(ledger, pins, forbidden_item_ids):
    """Each exact source-offset record is checked, without reading a whole private session."""
    capture_refs = ledger['owner_ui_capture_refs']
    need(isinstance(capture_refs,list) and capture_refs
         and len({str(path(v['path'])) for v in capture_refs}) == len(capture_refs),
         'Distinct actual Owner output capture refs required')
    allowed = {(o['group_id'], *operation_codes(o)) for o in ledger['media'].values()}
    observed=set(); count=0; checks=[]
    for value in capture_refs:
        doc=ref(value,pins)
        need(doc['schema'] == 'ROOT_ACTUAL_CUA_OUTPUT_CAPTURE'
             and doc['status'] == 'ACTUAL_VISIBLE_OWNER_CODES_TRANSFERRED'
             and SHA_RE.fullmatch(doc['source_record_sha256'])
             and isinstance(doc['actual_tool_call_id'],str) and doc['actual_tool_call_id'],
             'Actual CUA output capture identity differs')
        actual=bounded_actual_output_record(doc)
        captured=doc['actual_visible_code_records']
        need(captured == actual, 'Capture must retain every exact marker in the bounded actual output')
        for row in actual:
            item=capture_tuple(row)
            need(item[1] not in forbidden_item_ids, 'Withdrawn unpublished target appears in an actual Owner capture')
            need(item in allowed,'Actual captured Owner tuple outside final publication scope')
            observed.add(item)
        count += len(actual)
        checks.append(dict(capture_sha256=value['sha256'],source_record_sha256=doc['source_record_sha256'],
            source_byte_offset=doc['source_byte_offset'],actual_tool_call_id=doc['actual_tool_call_id'],
            exact_record_SHA_and_actual_marker_checked=True,actual_marker_rows=len(actual)))
    need(observed == allowed,'Every frozen Owner operation needs an actual output marker')
    return dict(capture_file_count=len(capture_refs),captured_record_count_including_retained_overlap=count,
        distinct_actual_Owner_tuples=len(observed),all_current_tuples_covered=True,
        bounded_actual_output_record_checks=checks,whole_private_session_replay_claim=False,
        duplicate_chronological_capture_rows_are_not_additional_UI_publications=True)



def unpublished_scope_withdrawals(cfg, ledger, groups, targets, before_details, allowed_extras, core_gaps, pins):
    """One observed withdrawal before UI; the earlier scope remains pinned history, not current authority."""
    values=ledger['withdrawn_unpublished_scope_adoptions']
    need(isinstance(values,list) and len(values)==1 and values[0]['sha256']==UNPUBLISHED_WITHDRAWAL_SHA
         and isinstance(cfg['unpublished_scope_withdrawals'],list) and len(cfg['unpublished_scope_withdrawals'])==1
         and same_ref(values[0],cfg['unpublished_scope_withdrawals'][0]), 'Exact ROOT unpublished withdrawal must be ledger/binding pinned')
    value=values[0]; doc=ref(value,pins); gid='ELECON-IMG-ZIL131-FUEL-TANKER'
    withdrawn={WITHDRAWN_MINIGRAD_UID}; retained={'0aa18287-5b12-4d86-8b92-8a2255bed2e0'}
    asset=ledger['accepted_assets'][gid]; group=groups[gid]
    need(doc['schema']=='ROOT_UNPUBLISHED_SCOPE_ADOPTION_WITHDRAWAL'
         and doc['status']=='ROOT_WITHDRAWN_BEFORE_ANY_TARGET_PUBLICATION'
         and doc['group_id']==gid and doc['sha256']==asset['sha256']=='9165eacb61d0a7ae5a0568af1275c35acbef0d49e2a03c6be380609934375ce0'
         and ids(doc['withdrawn_target_ids'])==withdrawn and ids(doc['retained_target_ids'])==retained
         and ids(asset['target_ids'])==ids(group['target_ids'])==retained
         and 'scope_adoption' not in asset and 'scope_adoption' not in group
         and not withdrawn&targets and not withdrawn&set(ledger['media'])
         and withdrawn<=allowed_extras and retained<=core_gaps,
         'Withdrawn MiniGrad target must be absent from all final scopes/operations; retained core remains initial-only')
    need(same_ref(doc['initial_native_adoption'],asset['root_adoption']), 'Withdrawal initial native authority differs')
    initial=ref(doc['initial_native_adoption'],pins); old=ref(doc['withdrawn_scope_adoption'],pins)
    need(old['schema']=='ROOT_POSITIVE_SCOPE_ADOPTION' and old['status']=='ROOT_ACCEPTED_ADDITIONAL_BASE_VEHICLE_TARGET'
         and old['group_id']==gid and old['native_sha256']==old['sha256']==doc['sha256']
         and ids(initial['target_ids'])==ids(old['initial_target_ids'])==retained
         and ids(old['additional_target_ids'])==withdrawn and ids(old['target_ids'])==retained|withdrawn
         and same_ref(old['initial_native_adoption'],asset['root_adoption'])
         and same_ref(old['outside_review_ref'],cfg['root_outside_body_adoption'])
         and same_ref(old['outside_candidate_scope'],ref(cfg['outside_physical_review'],pins)['candidate_scope'])
         and same_ref(old['outside_before_detail'],cfg['external_candidate_detail_baseline'])
         and old['generation_calls']==0 and old['new_pixel_transforms']==[]
         and stamp(initial)<=stamp(old)<=stamp(doc), 'Earlier expanded scope/chronology must remain exact withdrawn history')
    for key in ('source_review_ref','outside_review_ref','outside_candidate_scope','outside_before_detail'):
        binary(old[key],pins)
    for rr in old['source_refs']:
        binary(rr,pins)
    binary(doc['actual_source'],pins); binary(doc['independent_review'],pins)
    need(any(same_ref(doc['actual_source'],rr) for rr in old['source_refs'])
         and doc['ROOT_FULL_viewed'] is True and isinstance(doc['reason'],str) and doc['reason'].strip()
         and all(type(doc[k]) is int and doc[k]==0 for k in ('actual_owner_publications_for_withdrawn_targets','production_mutations','new_generation_calls'))
         and doc['new_pixel_transforms']==[]
         and all(before_details[(uid,loc)]['primary_image'] is None for uid in withdrawn for loc in ('ru','en')),
         'ROOT FULL source/reason/zero-action withdrawal and actual before-detail emptiness required')
    need(targets==core_gaps|(allowed_extras-withdrawn), 'Final scope must contain all57 core gaps plus exactly19 retained outside positives')
    return withdrawn,[dict(withdrawal=value,group_id=gid,withdrawn_target_ids=sorted(withdrawn),retained_target_ids=sorted(retained),
        initial_native_adoption=doc['initial_native_adoption'],withdrawn_scope_adoption=doc['withdrawn_scope_adoption'],
        actual_source=doc['actual_source'],independent_review=doc['independent_review'],reason=doc['reason'],
        earlier_scope_preserved_as_withdrawn_history=True,no_actual_Owner_publication_allowed=True)]


def reuse_lineage(asset, before, pins):
    source = asset['source_public_item_id']; media = asset['source_public_media_id']; digest = asset['sha256']
    need(source in before and before[source]['primary_image'] and before[source]['primary_image']['media_id'] == media, 'Reuse donor is not current baseline media')
    proof = asset['source_proof']; data = ref(proof, pins); obj = pointer(data, proof['pointer']); fields = proof['literal_fields']
    need(isinstance(fields, dict) and fields and all(k in obj and obj[k] == v for k, v in fields.items()), 'Reuse proof must declare literal current fields')
    if 'published_event_media_id' in fields:
        need(fields['item_id'] == source and fields['published_event_media_id'] == media and fields['master_sha256'] == digest, 'Published event source/media/SHA differs')
        need(fields['event_type'] == 'published' and fields['current_step'] == 'completed' and fields['quick_status'] == 'published' and fields['processing_status'] == 'approved', 'Published event incomplete')
    elif 'owner_UI_sha_readback_exact' in fields:
        need(fields['item_id'] == source and fields['media_id'] == media and fields['original_sha256'] == digest, 'Actual retained Owner-operation tuple differs')
        need(fields['owner_UI_sha_readback_exact'] is True and fields['status'] == 'OWNER_UI_PUBLISHED_SHA_EXACT' and fields['rights_basis'] == 'generated' and fields['rights_confirmed'] is True, 'Retained Owner operation/rights incomplete')
    elif 'actual_owner_original_sha_witness' in fields:
        need(proof['sha256']=='f14004d4da2665fab29eb0d1156573d00ed7c4e1178aa9e219c5e6722a845418'
             and proof['pointer']=='/media/ELECON-BASE-ZIL131-CANVAS'
             and source=='499c87d4-e6f8-46ac-8487-f11d64d49153'
             and media=='205c890d-714f-5808-ab24-0d957b6a2c9e'
             and digest=='424a0cf37a491fe6b1c8e039ae8162800138f4a7986c92d78956a63afa0fbab4',
             'Only exact registered Elecon ZIL131 retained witness shape is supported')
        need(fields['target_item_id']==source and fields['media_id']==media
             and fields['original_sha256']==fields['source_original_sha256']==digest
             and fields['state']=='published' and fields['actual_owner_original_sha_witness'] is True
             and fields['source_item_id'] in before
             and before[fields['source_item_id']]['primary_image']['media_id']==fields['source_media_id']
             and all(SHA_RE.fullmatch(fields[k]) for k in ('selection_fingerprint','publication_fingerprint')),
             'Actual retained Elecon publication witness/source lineage differs')
    elif 'witness' in fields:
        need(fields['target_item_id'] == source and fields['media_id'] == media and fields['original_sha256'] == digest and fields['witness'] is True and fields['state'] == 'published', 'Literal retained Owner witness differs')
    else:
        need(False, 'Unsupported reuse lineage shape; no synthetic field aliases')
    if 'asset_pointer' in proof:
        historic = pointer(data, proof['asset_pointer'])
        need(historic['sha256'] == digest and path(historic['native_path']) == path(asset['native_path']) and source in historic['targets'], 'Literal historical asset/current Owner source differs')
        for key in ('root_QA', 'independent_QA'):
            if key + '_path' in historic:
                ref({'path': historic[key + '_path'], 'sha256': historic[key + '_sha256']}, pins)
    if 'source_proposal' in asset:
        ref(asset['source_proposal'], pins)
    need(asset.get('new_pixel_transforms', []) == [] and asset.get('new_generation_calls', 0) == 0, 'Reuse cannot transform/generate new pixels')
    return {'source_item_id': source, 'source_media_id': media, 'sha256': digest, 'proof_path': str(path(proof['path'])), 'proof_pointer': proof['pointer']}


def unique_rows(rows, key, label):
    need(isinstance(rows, list), label + ': list required')
    result = {row[key]: row for row in rows}
    need(len(rows) == len(result), label + ': duplicate identity')
    return result


def stable_fields(row):
    return {k: v for k, v in row.items() if k != 'primary_image'}


def pin_group_facts(group, pins):
    for key in ('source_refs','factual_carrier_refs'):
        values=group.get(key,[])
        need(isinstance(values,list),'Factual group reference list required')
        for value in values:
            if key=='source_refs' and 'sha256' not in value:
                actual=value['actual_sha256']
                need(value['FULL_viewed_by_A_in_this_review'] is True
                     and isinstance(value['path'],str) and value['path'].strip()
                     and isinstance(actual,str) and SHA_RE.fullmatch(actual)
                     and ('expected_sha256' not in value or value['expected_sha256']==actual)
                     and ('available' not in value or value['available'] is True),
                     'Literal FULL source photo actual_sha256/expected/availability identity required')
                raw=binary({'path':value['path'],'sha256':actual},pins)
            else:
                raw=binary(value,pins)
            if 'pointer' in value:
                pointer(json.loads(raw),value['pointer'])
    for key in ('source_factual_body_adoption','root_factual_body_adoption'):
        if key in group:
            binary(group[key],pins)


def group_in_plan(plan_ref, gid, scope, pins, actual_GO_sha):
    doc=ref(plan_ref,pins)
    need(doc['schema'] == 'ELECON_INCREMENTAL_ROOT_POSITIVE_GROUP_ADOPTION'
         and doc['status'] == 'ROOT_POSITIVE_GROUPS_REVIEWED'
         and doc['root_work_contract']['sha256'] == CONTRACT_SHA,
         'Exact immutable Elecon incremental authority required')
    binary(doc['root_work_contract'],pins)
    matches=[g for g in doc['groups'] if g['group_id'] == gid]
    need(len(matches)==1 and ids(matches[0]['target_ids'])==scope
         and matches[0]['kind']=='new_generation','Exact initial group kind/scope differs')
    pin_group_facts(matches[0],pins)
    for key in ('root_factual_body_adoption','proposal_ref','factual_proposal'):
        if key in doc:
            binary(doc[key],pins)
    return doc


def produced_calls(ledger, groups, pins):
    """Only observed successful C/A receipt schemas; unobserved tool failures refuse."""
    calls = []; grants = set(); produced = {}; seal_paths = set(); output_paths = set()
    entries = ledger['generation_attempts']
    need(isinstance(entries, list) and entries
         and len(entries) == len({str(path(r['path'])) for r in entries}), 'Distinct actual call receipts required')
    for entry in entries:
        a = ref(entry, pins); gid = a['group_id']
        need(a.get('status') in {'GENERATED_PENDING_ROOT_AND_INDEPENDENT_QA','GENERATED_PENDING_ROOT_QA'},
             'Unobserved failed/other tool-attempt schema: explicit ROOT adapter review required')
        need(gid in groups and groups[gid]['kind'] == 'new_generation', 'Produced call outside final generated groups')
        need(a['schema']=='ELECON_ACTUAL_BUILTIN_GENERATION_RECEIPT_V1' and a['root_work_contract_sha256']==CONTRACT_SHA, 'Observed Elecon successful receipt/contract required')
        need(a['tool'] == 'image_gen.imagegen' and type(a['call_count_this_receipt']) is int
             and a['call_count_this_receipt'] == 1 and a['foreign_conditioning_pixels'] == 0
             and a['pixel_transforms'] == [] and a['byte_identical_copy'] is True
             and a['producer_FULL_viewed_actual_output'] is True, 'Actual one-call/zero-foreign native receipt required')
        digest = a['sha256']; need(digest == a['original_sha256'], 'Native original SHA differs')
        original = binary({'path': a['native_original_path'], 'sha256': digest}, pins)
        need(original == binary({'path': a['workspace_master_path'], 'sha256': digest}, pins), 'Original/workspace bytes differ')
        payloads = []
        if 'returned_png_payload_sha256' in a:
            payloads.append(a['returned_png_payload_sha256'])
            need(a['returned_PNG_payload_matches_native_original'] is True
                 and type(a['returned_png_payload_bytes']) is int
                 and a['returned_png_payload_bytes'] == len(original), 'Returned PNG payload identity differs')
        if 'tool_data_url_payload_sha256' in a:
            payloads.append(a['tool_data_url_payload_sha256'])
            need(a['tool_payload_matches_native_file'] is True, 'Tool data-URL/native identity not witnessed')
        if 'tool_payload_byte_size' in a:
            need(type(a['tool_payload_byte_size']) is int and a['tool_payload_byte_size'] == len(original), 'Tool payload byte size differs')
        need('recovery_status' not in a, 'Unobserved recovery shape requires explicit ROOT review')
        if 'retry_performed' in a:
            need(a['retry_performed'] is False, 'Receipt cannot conceal an additional tool attempt')
        if 'automatic_corrections' in a:
            need(a['automatic_corrections'] in (0,False), 'Only separately authorized calls are allowed')
        if 'actual_native_capture_support' in a:
            support=ref(a['actual_native_capture_support'],pins)
            need(support['schema']=='ELECON_ACTUAL_NATIVE_CAPTURE_SUPPORT_V1'
                 and support['status']=='ACTUAL_PAYLOAD_ORIGINAL_WORKSPACE_EXACT_PENDING_PRODUCER_FULL'
                 and support['group_id']==gid and support['sha256']==support['returned_png_payload_sha256']==digest
                 and support['returned_png_payload_bytes']==len(original)
                 and path(support['native_original_path'])==path(a['native_original_path'])
                 and path(support['workspace_master_path'])==path(a['workspace_master_path'])
                 and support['native_format']=='PNG' and support['dimensions']==[1536,1024]
                 and support['opaque'] is True and support['byte_identical_copy'] is True
                 and support['pixel_transforms']==[] and type(support['extra_calls_counted']) is int
                 and support['extra_calls_counted']==0 and support['technical']==a['technical']
                 and path(support['precall_seal_path'])==path(a['precall_seal_path'])
                 and support['precall_seal_sha256']==a['precall_seal_sha256']
                 and stamp(support)<=stamp(a),'Auxiliary native-capture tuple differs; it is not another call')
        need(payloads and all(v == digest for v in payloads), 'Observed tool payload SHA must equal native/copy SHA')
        native_path = str(path(a['native_original_path']))
        need(native_path not in output_paths, 'Same native output consumed as two tool calls'); output_paths.add(native_path)
        args = ref({'path': a['arguments_path'], 'sha256': a['arguments_sha256']}, pins)
        need(set(args) <= {'prompt', 'referenced_image_paths', 'transparent_background'}
             and isinstance(args['prompt'], str) and args['prompt'].strip()
             and args['transparent_background'] is False, 'Exact opaque builtin tool arguments required')
        seal_ref = {'path': a['precall_seal_path'], 'sha256': a['precall_seal_sha256']}
        seal = ref(seal_ref, pins); seal_path = str(path(seal_ref['path']))
        need(seal_path not in seal_paths, 'Actual precall seal consumed twice'); seal_paths.add(seal_path)
        authority = ref({'path': a['rootGO_ref'], 'sha256': a['rootGO_sha256']}, pins)
        need(authority['root_work_contract_sha256']==seal['root_work_contract_sha256']==CONTRACT_SHA
             and authority['foreign_conditioning_pixels']==0
             and seal['schema']=='ELECON_ACTUAL_PRECALL_SEAL_V1'
             and seal['tool']=='image_gen.imagegen', 'ROOT GO/precall contract/tool differs')
        named_seal = 'root_GO' in seal
        if named_seal:
            need(seal['status']=='SEALED_IMMEDIATELY_BEFORE_ONE_AUTHORIZED_BUILTIN_CALL'
                 and seal['foreign_conditioning_image_count']==0 and seal['retry_authorized'] is False,
                 'Observed named ROOT GO seal boundary differs')
            seal_GO=seal['root_GO']; plan_ref=seal['root_positive_plan']
        else:
            need(seal['foreign_conditioning_pixels']==0, 'Precall foreign-input boundary differs')
            seal_GO={'path':seal['rootGO_ref'],'sha256':seal['rootGO_sha256']}
            plan_ref=seal['root_positive_group_adoption']
        need(seal['group_id'] == gid and path(seal['arguments_path']) == path(a['arguments_path'])
             and seal['arguments_sha256'] == a['arguments_sha256'], 'Exact precall argument seal differs')
        need(same_ref(seal_GO,{'path':a['rootGO_ref'],'sha256':a['rootGO_sha256']}), 'Precall ROOT GO differs')
        counts = [seal[k] for k in ('call_count_authorized_this_seal', 'call_count_authorized',
                                   'authorized_calls', 'calls_authorized') if k in seal]
        need((named_seal and not counts) or (counts and all(type(v) is int and v==1 for v in counts)),
             'Observed seal must authorize one actual invocation; named seal additionally needs exact one-call GO row below')
        scope = ids(a['target_ids'])
        need(scope == ids(seal['target_ids']) and scope <= ids(groups[gid]['target_ids']),
             'Produced initial scope is not within final ROOT scope')
        need(same_ref(plan_ref, authority['root_positive_group_adoption']), 'GO/precall immutable plan differs')
        initial_plan = group_in_plan(plan_ref, gid, scope, pins, a['rootGO_sha256'])
        declared_plans=[a[k] for k in ('root_positive_group_adoption','root_positive_plan') if k in a]
        need(declared_plans and all(same_ref(v,plan_ref) for v in declared_plans), 'Produced receipt literal plan differs')
        matches = [(i, row) for i, row in enumerate(authority['rows'])
                   if row['group_id'] == gid and path(row['arguments_path']) == path(a['arguments_path'])
                   and row['arguments_sha256'] == a['arguments_sha256']]
        need(len(matches) == 1, 'Exactly one ROOT GO row must match actual arguments'); index, row = matches[0]
        need(ids(row['target_ids']) == scope, 'ROOT GO target tuple differs')
        need(authority['schema']=='ROOT_BUILTIN_GENERATION_GO' and authority['automatic_retries_authorized'] is False
             and type(authority['other_calls_authorized']) is int and authority['other_calls_authorized']==0, 'ROOT finite GO/no automatic further calls required')
        initial = authority['status'] in {'ROOT_AUTHORIZED_BUILTIN_INITIAL_CALLS_ONLY', 'ROOT_AUTHORIZED_BUILTIN_INITIAL_ONLY'}
        correction = authority['status'] in {'ROOT_AUTHORIZED_BUILTIN_OWN_CORRECTION_ONLY',
                                              'ROOT_AUTHORIZED_BUILTIN_OWN_CORRECTIONS_ONLY',
                                              'ROOT_AUTHORIZED_BUILTIN_CORRECTION_CALLS_ONLY'}
        need(initial or correction, 'Unreviewed ROOT GO schema/status')
        count_keys = ('initial_calls_authorized',) if initial else ('correction_calls_authorized', 'corrective_calls_authorized')
        granted = [row[k] for k in count_keys if k in row]
        need(granted and all(type(v) is int and v == 1 for v in granted), 'ROOT grants exactly one call')
        grant = (str(path(a['rootGO_ref'])), a['rootGO_sha256'], index)
        need(grant not in grants, 'ROOT GO row consumed twice'); grants.add(grant)
        need(stamp(initial_plan) <= stamp(authority) <= stamp(seal) <= stamp(a), 'Plan/GO/precall/completion chronology differs')
        if 'actual_tool_success_at_utc' in a:
            success_time = datetime.fromisoformat(a['actual_tool_success_at_utc'].replace('Z', '+00:00'))
            need(success_time.tzinfo is not None and stamp(seal) <= success_time <= stamp(a),
                 'Recovered successful tool time must follow exact precall and precede durable recovery receipt')
        inputs = args.get('referenced_image_paths', [])
        need(isinstance(inputs, list) and all(isinstance(v, str) for v in inputs), 'Conditioning path list type differs')
        if named_seal:
            if initial:
                need(seal['call_kind']=='FRESH_TEXT_ONLY_INITIAL' and seal['initial_conditioning_image_count']==0
                     and type(seal['actual_calls_completed_before_this_seal']) is int
                     and seal['actual_calls_completed_before_this_seal']==0,'Named initial seal must precede its sole fresh call')
            else:
                need(seal['call_kind']=='ONE_PREVIOUS_OWN_SAME_GROUP_CORRECTION'
                     and seal['conditioning_mode']=='ONE_PREVIOUS_OWN_SAME_GROUP_NATIVE'
                     and seal['own_conditioning_image_count']==1
                     and type(seal['actual_calls_of_this_exact_version_before_seal']) is int
                     and seal['actual_calls_of_this_exact_version_before_seal']==0
                     and len(inputs)==1 and path(seal['own_edit_target']['path'])==path(inputs[0])
                     and seal['own_edit_target']['sha256']==row['own_edit_target_sha256']
                     and seal['own_edit_target']['FULL_viewed_immediately_before_seal'] is True,
                     'Named correction seal must precede one exact same-group own-input edit')
                binary(seal['own_edit_target'],pins); ref(seal['own_edit_target']['actual_own_prior_receipt'],pins)
        if 'actual_payload_witness' in a:
            witness=ref(a['actual_payload_witness'],pins)
            need(witness['schema']=='ELECON_ACTUAL_SUCCESSFUL_BUILTIN_PAYLOAD_WITNESS_V1'
                 and witness['tool']=='image_gen.imagegen' and witness['group_id']==gid
                 and witness['payload_mime_type']=='image/png' and witness['actual_result_keys']==['image_url','output_hint']
                 and witness['tool_data_url_payload_sha256']==digest and witness['tool_payload_byte_size']==len(original)
                 and path(witness['arguments_path'])==path(a['arguments_path'])
                 and witness['arguments_sha256']==a['arguments_sha256']
                 and same_ref(witness['precall_seal'],seal_ref)
                 and witness['foreign_conditioning_pixels']==0 and witness['call_count_this_witness']==1
                 and witness['automatic_retry'] is False and stamp(seal)<=stamp(witness)<=stamp(a),
                 'Actual successful payload witness differs; support is not an extra call')
            hinted_paths=re.findall(r'as (/[^\n]+?\.png) by default\.',witness['actual_output_hint'])
            need(len(hinted_paths)==1 and path(hinted_paths[0])==path(a['native_original_path']),
                 'Actual returned output_hint/native-original path differs')
            if initial:
                need(witness['conditioning_mode']=='FRESH_TEXT_ONLY' and witness['conditioning_image_count']==0, 'Initial payload witness must have zero inputs')
            else:
                need(witness['conditioning_mode']=='ONE_PREVIOUS_OWN_SAME_GROUP_NATIVE' and witness['conditioning_image_count']==1, 'Corrective payload witness must have one own input')
        if 'canonical_inspection' in a:
            inspection=ref(a['canonical_inspection'],pins)
            need(inspection['schema']=='ELECON_CANONICAL_NATIVE_INSPECTION_V1' and inspection['group_id']==gid
                 and inspection['native']['sha256']==digest and path(inspection['native']['path'])==path(a['workspace_master_path'])
                 and inspection['canonical_runtime']['sha256']==STANDARD_SOURCE_SHA
                 and inspection['technical']==a['technical'], 'Original canonical inspection documentary tuple differs')
            binary(inspection['canonical_runtime'],pins)
        if initial:
            need(authority['conditioning_mode'] in {'FRESH_TEXT_ONLY','FRESH_TEXT_ONLY_ZERO_INPUTS'} and not inputs, 'Initial call must use zero conditioning images')
            if 'conditioning_mode' in a:
                need(a['conditioning_mode'] == 'FRESH_TEXT_ONLY', 'Initial receipt mode differs')
            if 'conditioning_images' in a:
                need(a['conditioning_images'] == [], 'Initial receipt declares conditioning pixels')
        else:
            need(len(inputs) == 1 and authority['conditioning_mode'] == 'ONE_PREVIOUS_OWN_SAME_GROUP_NATIVE',
                 'Edit requires one previous same-group OWN native only')
        call = dict(receipt=a, receipt_ref=entry, arguments=args, inputs=inputs, initial=initial,
                    initial_plan_ref=plan_ref, seal_time=stamp(seal), completed_time=stamp(a), row=row)
        calls.append(call); produced.setdefault(digest, []).append(call)
    actual_paths={str(p.resolve()) for base in ('reuse-audit','body-audit','scope-audit')
                  for p in (W/base/'generation/receipts').glob('*.json')
                  if json.loads(p.read_text()).get('tool')=='image_gen.imagegen'}
    need(actual_paths=={str(path(v['path'])) for v in entries}, 'Frozen generation register omits or adds an actual producer receipt')
    for call in calls:
        if call['initial']:
            continue
        input_path = path(call['inputs'][0]); digest = sha(input_path.read_bytes())
        earlier = [v for v in produced.get(digest, []) if v['receipt']['group_id'] == call['receipt']['group_id']
                   and v['completed_time'] < call['seal_time']
                   and input_path in {path(v['receipt']['native_original_path']), path(v['receipt']['workspace_master_path'])}]
        need(len(earlier) == 1 and call['row']['own_edit_target_sha256'] == digest,
             'Correction must condition only the exact earlier same-group own native path/SHA')
        binary({'path': str(input_path), 'sha256': digest}, pins)
    for gid, group in groups.items():
        if group['kind'] == 'new_generation':
            need(sum(c['initial'] and c['receipt']['group_id'] == gid for c in calls) == 1,
                 'Exactly one fresh-text initial call per generated subject')
    return calls, produced


def revoked_generation_grants(cfg, calls, pins):
    values=cfg['generation_grant_revocations']
    need(isinstance(values,list) and len(values)==1 and values[0]['sha256']==REVOCATION_SHA,
         'Exact immutable two-uncalled-row revocation is required')
    doc=ref(values[0],pins)
    expected={'ELECON-IMG-KAMAZ55102-AGRICULTURAL-DUMP','ELECON-IMG-KAMAZ55105-AGRICULTURAL-DUMP'}
    need(doc['schema']=='ROOT_UNCONSUMED_GENERATION_GRANT_REVOCATION'
         and set(doc['revoked_group_ids'])==expected and len(doc['revoked_group_ids'])==2
         and type(doc['old_version']) is int and doc['old_version']==2
         and type(doc['actual_calls']) is int and doc['actual_calls']==0
         and doc['oldGO']['sha256']=='3cacca06c87eb1684c7167385212f5ecda75771093b4d9a6b7391200acd2d13a',
         'Literal two-row unconsumed revocation differs')
    old=ref(doc['oldGO'],pins)
    need(stamp(old)<stamp(doc) and len([r for r in old['rows'] if r['group_id'] in expected])==2,
         'Revocation must name exactly two rows of the original finite GO')
    need(not any(c['receipt']['group_id'] in expected
                 and c['receipt']['rootGO_sha256']==doc['oldGO']['sha256'] for c in calls),
         'Revoked agri-v2 grants cannot be consumed as actual tool calls')
    return dict(revocation_ref=values[0],revoked_group_ids=sorted(expected),revoked_grants=2,
        actual_calls_consuming_revoked_rows=0,unused_precall_seal_is_not_a_tool_call=True,
        version_label_skip_does_not_imply_a_missing_call=True)


def detail_baseline(value, expected_sha, status, expected_ids, before_by_locale, pins):
    need(value['sha256'] == expected_sha, 'Prepublication detail snapshot pin differs')
    doc = ref(value, pins)
    need(doc['status'] == status and doc['global_baseline']['sha256'] == BASELINE_SHA
         and doc['authentication_or_cookies'] is False and doc['production_mutations'] is False,
         'Actual anonymous prepublication detail snapshot required')
    binary(doc['global_baseline'], pins)
    result = {}
    for row in doc['detail_rows']:
        uid, locale = row['item_id'], row['locale']; key = (uid, locale)
        need(uid in expected_ids and locale in ('ru', 'en') and key not in result, 'Duplicate/out-of-scope before detail')
        p = row['projection']; rr = row['receipt']; old_list = before_by_locale[locale][uid]
        need(p['id'] == uid and rr['status'] == 200 and rr['content_type'] == 'application/json'
             and rr['authenticated'] is False and SHA_RE.fullmatch(rr['sha256']), 'Before detail actual JSON witness differs')
        need({k:v for k,v in stable_fields(p).items() if k != 'aliases'}
             == {k:v for k,v in stable_fields(old_list).items() if k != 'aliases'},
             'Before detail/list non-alias stable fields differ')
        need(isinstance(p['aliases'], list) and p['aliases'] == sorted(set(p['aliases'])), 'Exact sorted before-detail aliases required')
        if old_list['primary_image'] is None:
            need(p['primary_image'] is None, 'Before detail target was not empty')
        else:
            image = dict(p['primary_image']); image['width'], image['height'] = old_list['primary_image']['width'], old_list['primary_image']['height']
            need(image == old_list['primary_image'], 'Protected before detail/list primary differs beyond derivative size')
        result[key] = p
    need(set(result) == {(uid, loc) for uid in expected_ids for loc in ('ru', 'en')}
         and doc['detail_JSON_GET_count'] == 2 * len(expected_ids), 'Exact prepublication detail coverage required')
    return doc, result


def local_inputs(binding_path, binding_sha, ledger_path, ledger_sha):
    """Pure-local validation for ROOT; this function never fetches or mutates inputs."""
    pins = {str(Path(__file__).resolve()): sha(Path(__file__).read_bytes())}
    cfg = ref({'path': str(binding_path), 'sha256': binding_sha}, pins)
    need(cfg['ready_for_final_http'] is True and cfg['verification_code_sha256'] == pins[str(Path(__file__).resolve())],
         'ROOT external runtime/code binding required')
    for key, digest in [('baseline', BASELINE_SHA), ('root_work_contract', CONTRACT_SHA),
                        ('public_helper', HELPER_SHA), ('root_support', ROOT_SUPPORT_SHA)]:
        need(cfg[key]['sha256'] == digest, 'Reviewed authority/helper pin differs: ' + key)
    b = ref(cfg['baseline'], pins); c = ref(cfg['root_work_contract'], pins)
    binary(cfg['root_support'], pins)  # Pin only. Never import the mutation-capable local ledger helper.
    need(b['status'] == 'PASS_PUBLIC_SCOPE' and b['total_current_items'] == 4045
         and b['final_primary_media'] == 1708, 'Actual preceding public NET baseline required')
    before_by_locale = {loc: unique_rows(b['global_public_census'][key], 'id', 'Baseline '+loc)
                        for loc, key in [('ru', 'items_ru'), ('en', 'items')]}
    before = before_by_locale['en']
    need(len(before) == len(before_by_locale['ru']) == 4045 and set(before) == set(before_by_locale['ru']), 'Baseline RUEN UUID coverage differs')
    need(all(sum(bool(row['primary_image']) for row in rows.values()) == 1708
             for rows in before_by_locale.values()), 'Baseline image count differs')
    need(c['baseline']['sha256'] == BASELINE_SHA and c['core_scope']['sha256'] == CORE_SCOPE_SHA
         and c['site_items_before'] == 4045 and c['site_primary_images_before'] == 1708,
         'Actual Elecon root contract differs')
    scope_doc = ref(c['core_scope'], pins)
    core = ids(scope_doc['core_ids']); core_gaps = ids(scope_doc['core_gap_ids']); protected = ids(scope_doc['protected_core_ids'])
    need({u for u,r in before.items() if r['manufacturer_id']==MAKER}==core
         and scope_doc['manufacturer_id']==MAKER, 'Exact maker62 current baseline scope differs')
    need(len(core) == c['core_count'] == scope_doc['core_count'] == 62
         and len(core_gaps) == c['core_gaps_before'] == scope_doc['core_gaps_before'] == 57
         and len(protected) == c['protected_core_count'] == 5
         and core_gaps | protected == core and not core_gaps & protected, 'Core62/gaps57/protected5 partition differs')
    need(all(before[u]['primary_image'] is None for u in core_gaps)
         and all(before[u]['primary_image'] for u in protected), 'Core baseline image states differ')
    need(cfg['outside_physical_review']['sha256'] == OUTSIDE_REVIEW_SHA, 'Reviewed final101 physical outcome pin differs')
    outside=ref(cfg['outside_physical_review'],pins)
    need(outside['schema']=='ELECON_OUTSIDE101_FINITE_PHYSICAL_REVIEW_CLOSURE_V1'
         and outside['status']=='EXACT101_OUTCOMES_CLOSED_PROPOSALS_ONLY_WITH_SSM1284_RESTRICTION'
         and outside['candidate_scope']['sha256']==OUTSIDE_SCOPE_SHA
         and same_ref(outside['actual_before202_DETAIL'],cfg['external_candidate_detail_baseline']),
         'Exact final101 effective physical review required')
    outside_rows=unique_rows(outside['rows'],'target_id','Outside101 physical review')
    allowed_extras={u for u,row in outside_rows.items() if row['effective_proposal_class']=='POSITIVE_COMPATIBLE'}
    need(len(outside_rows)==101 and len(allowed_extras)==20 and not set(outside_rows)&core
         and all(u in before and before[u]['primary_image'] is None for u in outside_rows),
         'Outside101/qualified20 baseline envelope differs')
    need(cfg['root_outside_body_adoption']['sha256']==ROOT_OUTSIDE20_SHA,
         'Exact ROOT twenty-source factual body adoption pin required')
    root_outside=ref(cfg['root_outside_body_adoption'],pins)
    need(root_outside['schema']=='ROOT_OUTSIDE_PHYSICAL_BODY_ADOPTION'
         and root_outside['status']=='ROOT_FULL_PHOTO_BODY_COMPATIBILITY_ACCEPTED_NATIVE_STILL_REQUIRED'
         and same_ref(root_outside['outside101_closure'],cfg['outside_physical_review'])
         and root_outside['ROOT_FULL_viewed_all20_sources'] is True
         and root_outside['ordinary_colour_ignored'] is True and root_outside['granularity']=='base_vehicle'
         and set(unique_rows(root_outside['rows'],'target_id','ROOT20 source bodies'))==allowed_extras,
         'ROOT20 carrier must exactly match effective final101 positives; it is not a native adoption')
    for row in root_outside['rows']:
        for value in row['source_paths']:
            binary(value,pins)
        binary(row['evidence'],pins)
    outside_refs=[cfg['outside_physical_review'],*outside['chunks'],cfg['root_outside_body_adoption']]
    for value in [*outside['chunks'],outside['restriction_addendum'],*outside['source_registry_pins']]:
        binary(value,pins)
    for row in outside_rows.values():
        evidence=row['evidence']; carrier=ref(evidence,pins)
        need(any(same_ref(evidence,v) for v in outside['chunks']), 'Outside row factual carrier must belong to final pinned chunks')
        literal=pointer(carrier,evidence['JSON_pointer'])
        need(literal['outside_target_id']==row['target_id'], 'Outside row source pointer identity differs')
    cd, core_details = detail_baseline(cfg['core_detail_baseline'], CORE_DETAIL_SHA,
        'PASS_ACTUAL_PREPUBLICATION_CORE_DETAILS', core, before_by_locale, pins)
    need(same_ref(cd['core_scope'], c['core_scope']), 'Core detail/scope pin differs')
    od = ref(cfg['external_candidate_detail_baseline'], pins)
    external_scope = ref(od['candidate_scope'], pins)
    need(ids(external_scope['candidate_ids']) == set(outside_rows) and external_scope['baseline']['sha256'] == BASELINE_SHA
         and same_ref(od['candidate_scope'],outside['candidate_scope']),
         'Outside detail captured a different candidate set')
    _, outside_details = detail_baseline(cfg['external_candidate_detail_baseline'], OUTSIDE_DETAIL_SHA,
        'PASS_ACTUAL_PREPUBLICATION_EXTERNAL_CANDIDATE_DETAILS', set(outside_rows), before_by_locale, pins)
    before_details = {**core_details, **outside_details}
    plan = ref(cfg['positive_plan'], pins)
    need(plan['status'] == 'ROOT_POSITIVE_TARGETS_FROZEN' and plan['baseline']['sha256'] == BASELINE_SHA
         and plan['root_work_contract_sha256'] == CONTRACT_SHA, 'Final ROOT positive plan not frozen')
    need(ids(plan['core_UUIDs']) == core and ids(plan['protected_core_UUIDs']) == protected, 'Final core/protected plan differs')
    binary(plan['baseline'],pins)
    groups = unique_rows(plan['groups'], 'group_id', 'Final ROOT groups')
    need(groups and all(g['kind'] in KINDS for g in groups.values()), 'Final group kinds differ')
    targets = set()
    for g in groups.values():
        target_set = ids(g['target_ids']); need(not targets & target_set, 'Same target assigned to multiple assets'); targets |= target_set
    need(core_gaps <= targets and targets - core_gaps <= allowed_extras and not targets & protected
         and all(before[u]['primary_image'] is None for u in targets), 'Only57core gaps plus explicitly qualified/ROOT-adopted outside empties are eligible')
    need(ids(plan['positive_target_ids']) == targets and plan['new_binding_count'] == len(targets)
         and plan['core_count'] == 62 and plan['core_image_gaps_before'] == 57
         and plan['additional_confirmed_compatible_targets'] == len(targets - core_gaps), 'Final plan dynamic target arithmetic differs')
    need(plan['new_master_count'] == sum(g['kind'] == 'new_generation' for g in groups.values())
         and plan['reused_master_count'] == sum(g['kind'] == 'existing_registered_original' for g in groups.values()), 'Final group kind arithmetic differs')
    need(same_ref(cfg['frozen_ledger'],{'path':str(ledger_path),'sha256':ledger_sha}), 'External binding/frozen ledger tuple differs')
    L = ref({'path': str(ledger_path), 'sha256': ledger_sha}, pins)
    need(L['status'] == FINAL_LEDGER_STATUS and L['baseline_sha256'] == BASELINE_SHA
         and L['root_work_contract_sha256'] == CONTRACT_SHA, 'Actual final frozen image ledger required')
    need(all(type(L[k]) is int and L[k] == 0 for k in ('items_changed', 'existing_images_replaced', 'new_card_creations',
                                                    'deletions', 'merges', 'deployments')), 'Image-only mutation boundary exceeded')
    need(not L.get('within_batch_image_corrections') and not L.get('superseded_asset_adoptions')
         and L.get('within_batch_replacements_count',0)==0, 'No within-batch replacement schema is authorized in this Elecon draft')
    assets = L['accepted_assets']; ops = L['media']
    need(set(assets) == set(groups) and set(ops) == targets
         and len({o['media_id'] for o in ops.values()}) == len(targets), 'Final assets/actual Owner operation union differs')
    withdrawn_ids,withdrawal_checks=unpublished_scope_withdrawals(cfg,L,groups,targets,before_details,allowed_extras,core_gaps,pins)
    accepted_shas = {a['sha256'] for a in assets.values()}
    need(len(accepted_shas) == len(assets), 'Distinct originals must not be separate asset groups')
    blocked = ref(cfg['blocked_native_shas'], pins); blocked_shas = blocked['blocked_sha256s']
    need(len(blocked_shas) == len(set(blocked_shas)) and all(isinstance(v,str) and SHA_RE.fullmatch(v) for v in blocked_shas)
         and not accepted_shas & set(blocked_shas), 'Blocked/native selection conflict')
    calls, produced = produced_calls(L, groups, pins)
    revocation_checks=revoked_generation_grants(cfg,calls,pins)
    need(set(produced) - accepted_shas <= set(blocked_shas), 'Every unselected successful output requires explicit ROOT blacklist')
    blocked_rows = unique_rows(blocked['rows'], 'sha256', 'ROOT blocked outputs')
    need(set(blocked_rows) == set(blocked_shas), 'ROOT blacklist rows/SHA list differ')
    for digest, row in blocked_rows.items():
        decision_ok = row['decision'] == 'REJECTED_DO_NOT_PUBLISH'
        need(row['ROOT_FULL_viewed'] is True and decision_ok
             and row['reasons'] and any(same_ref(row['receipt'], c['receipt_ref']) for c in produced.get(digest, [])),
             'Blocked output lacks actual produced receipt and ROOT FULL reason')
    standard_file = R / 'backend/src/scale_model_collection/catalogue_illustration_visual_standard.py'
    binary({'path': str(standard_file), 'sha256': STANDARD_SOURCE_SHA}, pins)
    sys.dont_write_bytecode = True
    standard = importlib.import_module('scale_model_collection.catalogue_illustration_visual_standard')
    need(Path(standard.__file__).resolve() == standard_file.resolve()
         and standard.VISUAL_STANDARD_CHECKSUM == STANDARD_SHA, 'Pinned canonical pure-raster inspection required')
    for call in calls:
        a=call['receipt']; p=path(a['workspace_master_path'])
        with Image.open(p) as im:
            im.load()
            need(im.format=='PNG' and im.size==(1536,1024) and im.convert('RGBA').getchannel('A').getextrema()==(255,255)
                 and not im.getexif() and not any(k.lower() in {'exif','xmp','xml:com.adobe.xmp'} for k in im.info), 'Actual produced native format/metadata differs')
        technical=standard.inspect_visual_standard_raster(p).model_dump(mode='json')
        if 'inspection_error' in a['technical']:
            need(call['receipt_ref']['sha256']=='7500bf9d0572c6762d5a5d804bbfccfe3a92e29870f47fff27ebbe3a4d8fc542'
                 and a['group_id']=='ELECON-IMG-KAMAZ53212-MILK-TANKER'
                 and a['sha256']=='b4db9c1f126e789340d981972e52e29808cd9e1434049f03a96d50d8804955f7'
                 and a['technical']=={'inspection_error': "ModuleNotFoundError: No module named 'pydantic'",'PASS_claim':False}
                 and a['sha256'] not in accepted_shas, 'Only exact nonselected milk initial may retain original dependency error')
            row=blocked_rows[a['sha256']]; supplement_ref=row['actual_canonical_supplement']
            need(supplement_ref['sha256']=='d030024c5b89cb10c3087a9adf5803b2d41ece105a01a38914b4e6349b1f785a',
                 'Exact observed backend-venv canonical supplement required')
            supplement=ref(supplement_ref,pins)
            need(supplement['schema']=='ELECON_CANONICAL_INSPECTION_DEPENDENCY_RECOVERY_V1'
                 and supplement['status']=='ACTUAL_CANONICAL_MODULE_EXECUTED_UNDER_EXISTING_BACKEND_VENV'
                 and same_ref(supplement['receipt'],call['receipt_ref'])
                 and supplement['master']['sha256']==a['sha256'] and path(supplement['master']['path'])==p
                 and supplement['canonical_runtime']['sha256']==STANDARD_SOURCE_SHA
                 and supplement['technical']==row['ROOT_recomputed_technical']==technical
                 and supplement['prior_system_python_missing_pydantic_error_preserved'] is True
                 and type(supplement['new_generation_calls']) is int and supplement['new_generation_calls']==0
                 and supplement['pixel_transforms']==[], 'Supplement cannot change historical error or imply another generation')
            binary(supplement['canonical_runtime'],pins)
        else:
            need(a['technical']==technical, 'Actual produced technical receipt differs')
    need(cfg['root_framing_supplements']['sha256']==FRAMING_SUPPLEMENTS_SHA,
         'Exact ROOT eight natural-height supplements manifest required')
    framing_manifest=ref(cfg['root_framing_supplements'],pins)
    need(framing_manifest['schema']=='ROOT_FRAMING_SUPPLEMENTS'
         and type(framing_manifest['count']) is int and framing_manifest['count']==8
         and len(framing_manifest['rows'])==8
         and framing_manifest['original_adoptions_and_technical_results_unchanged'] is True
         and len({str(path(v['path'])) for v in framing_manifest['rows']})==8,
         'Immutable eight-supplement manifest identity differs')
    framing_docs={}
    for value in framing_manifest['rows']:
        doc=ref(value,pins); gid=doc['group_id']
        need(gid not in framing_docs and gid in assets
             and 'framing_qualification_addendum' in assets[gid]
             and same_ref(value,assets[gid]['framing_qualification_addendum']),
             'Framing addendum must be an exact manifested final accepted-asset ref')
        framing_docs[gid]=(value,doc)
    need({gid for gid,a in assets.items() if 'framing_qualification_addendum' in a}==set(framing_docs),
         'Every final framing addendum must belong to the exact eight manifest entries')
    native_checks = []; lineage = []; kinds = {}; accepted_calls = set()
    for gid, asset in assets.items():
        pin_group_facts(groups[gid],pins)
        group = groups[gid]; kind = group['kind']; kinds[gid] = kind; target_set = ids(group['target_ids']); digest = asset['sha256']
        # LIVE asset target_ids is final; immutable first-adoption/receipt target_ids stays original.
        need(asset['group_id'] == gid and asset['asset_kind'] == kind
             and ids(asset['target_ids']) == target_set,
             'Final accepted asset scope differs from ROOT plan')
        binary({'path': asset['native_path'], 'sha256': digest}, pins)
        root = adoption(asset['root_adoption'], asset, kind, target_set, pins)
        initial_scope = ids(root['target_ids'])
        scope_ref = group.get('scope_adoption', asset.get('scope_adoption', asset['root_adoption']))
        if initial_scope != target_set:
            need('scope_adoption' in asset and same_ref(scope_ref, asset['scope_adoption'])
                 and not same_ref(scope_ref, asset['root_adoption']),
                 'Expanded scope needs separate later exact ROOT factual-body adoption')
            final_root = final_scope_adoption(scope_ref, asset, root, target_set, pins, outside_refs, outside['candidate_scope'], cfg['external_candidate_detail_baseline'])
        else:
            need(same_ref(scope_ref, asset['root_adoption']), 'Unnecessary distinct scope document needs ROOT schema review')
            final_root = root
        if kind == 'new_generation':
            matches = [call for call in produced.get(digest, []) if same_ref(call['receipt_ref'], asset['produced_receipt'])]
            need(len(matches) == 1, 'Accepted generated asset needs exact successful produced receipt'); call = matches[0]; a = call['receipt']
            need(a['group_id'] == gid and ids(a['target_ids']) == initial_scope
                 and a['arguments_sha256'] == asset['arguments_sha256']
                 and path(a['arguments_path']) == path(asset['arguments_path'])
                 and path(a['workspace_master_path']) == path(asset['native_path'])
                 and path(a['native_original_path']) == path(asset['native_original_path']), 'Accepted generated tuple differs')
            need(root['arguments_sha256'] == asset['arguments_sha256']
                 and path(root['arguments_path']) == path(asset['arguments_path'])
                 and same_ref(root['produced_receipt'], asset['produced_receipt'])
                 and path(root['native_original_path']) == path(asset['native_original_path'])
                 and same_ref(root['root_positive_group_plan'], call['initial_plan_ref'])
                 and stamp(a) <= stamp(root), 'ROOT adoption lacks exact produced tuple/initial plan/chronology')
            accepted_calls.add(str(path(call['receipt_ref']['path'])))
        else:
            reuse_plan=ref(root['root_positive_group_plan'],pins)
            need(reuse_plan['schema']=='ELECON_INCREMENTAL_ROOT_POSITIVE_GROUP_ADOPTION'
                 and reuse_plan['status']=='ROOT_POSITIVE_GROUPS_REVIEWED'
                 and reuse_plan['root_work_contract']['sha256']==CONTRACT_SHA,
                 'Registered-original initial ROOT group plan required')
            binary(reuse_plan['root_work_contract'],pins)
            reuse_groups=[g for g in reuse_plan['groups'] if g['group_id']==gid]
            need(len(reuse_groups)==1 and reuse_groups[0]['kind']=='existing_registered_original'
                 and ids(reuse_groups[0]['target_ids'])==initial_scope
                 and stamp(reuse_plan)<=stamp(root), 'Reuse initial group scope/chronology differs')
            pin_group_facts(reuse_groups[0],pins)
            for key in ('root_outside_body_adoption','root_factual_body_adoption'):
                if key in reuse_plan:
                    binary(reuse_plan[key],pins)
            need(root['source_public_item_id'] == asset['source_public_item_id']
                 and root['source_public_media_id'] == asset['source_public_media_id']
                 and root['source_proof'] == asset['source_proof'], 'ROOT reuse provenance differs')
            lineage.append({'group_id': gid, **reuse_lineage(asset, before, pins)})
        with Image.open(path(asset['native_path'])) as im:
            im.load()
            need(im.format == 'PNG' and im.size == (1536,1024)
                 and im.convert('RGBA').getchannel('A').getextrema() == (255,255)
                 and not im.getexif() and not any(k.lower() in {'exif','xmp','xml:com.adobe.xmp'} for k in im.info),
                 'Exact native opaque PNG/metadata gate')
        tech = standard.inspect_visual_standard_raster(path(asset['native_path'])).model_dump(mode='json')
        need(tech['exact_canvas'] and tech['opaque_canvas'] and tech['background_compliant'] and tech['clipping'] != 'fail',
             'Canonical technical gate; framing remains separately ROOT-qualified')
        framing_qualification=root.get('advisory_framing_exception'); framing_addendum_ref=None
        if gid in framing_docs:
            framing_addendum_ref,extra=framing_docs[gid]
            need(root.get('advisory_framing_exception') is None and tech['passenger_car_target']!='pass'
                 and 'framing_qualification_addendum' in group
                 and same_ref(group['framing_qualification_addendum'],framing_addendum_ref),
                 'Later framing supplement is only fallback for original None and exact final group ref')
            need(extra['schema']=='ROOT_IMAGE_FRAMING_QUALIFICATION_ADDENDUM'
                 and extra['status']=='ROOT_ACCEPTED_NATURAL_NONCAR_PROPORTIONS'
                 and extra['group_id']==gid and extra['sha256']==digest
                 and path(extra['native_path'])==path(asset['native_path'])
                 and same_ref(extra['initial_root_adoption'],asset['root_adoption'])
                 and all(extra[k] is True for k in ('ROOT_FULL_viewed','balanced_complete_vehicle',
                                                  'natural_proportions_without_distortion'))
                 and extra['canonical_technical']==tech and .65<=tech['subject_width_ratio']<=.73
                 and tech['background_compliant'] is True and tech['clipping']=='pass'
                 and stamp(root)<=stamp(extra)
                 and type(extra['new_generation_calls']) is int and extra['new_generation_calls']==0
                 and type(extra['production_mutations']) is int and extra['production_mutations']==0
                 and extra['new_pixel_transforms']==[]
                 and isinstance(extra['advisory_framing_exception'],str)
                 and extra['advisory_framing_exception'].strip(),
                 'Exact later ROOT natural-height qualification/native/canonical/zero-action tuple differs')
            framing_qualification=extra['advisory_framing_exception']
        else:
            need('framing_qualification_addendum' not in group,
                 'Unmanifested final group framing addendum refused')
        if tech['passenger_car_target']!='pass':
            need(isinstance(framing_qualification,str) and framing_qualification.strip(),
                 'Non-pass framing requires explicit honest ROOT advisory qualification')
        if kind == 'new_generation':
            need(a['technical'] == tech, 'Produced pure technical receipt differs from current native inspection')
        native_checks.append(dict(group_id=gid,kind=kind,sha256=digest,technical=tech,
            framing_advisory_result=tech['passenger_car_target'],ROOT_framing_qualification=framing_qualification,
            framing_qualification_addendum=framing_addendum_ref,
            framing_qualification_is_later_documentary_only=framing_addendum_ref is not None))
        for uid in target_set:
            op = ops[uid]; need(stamp(root if uid in initial_scope else final_root)<=stamp(op),'Owner publication must follow the adoption authorizing that exact target')
            need(str(UUID(op['media_id'])) == op['media_id'], 'Canonical new media UUID required')
            need(op['group_id'] == gid and op['item_id'] == uid
                 and op['original_sha256'] == op['actual_owner_original_sha256'] == digest
                 and op['actual_owner_original_sha_verified'] is True, 'Actual Owner/native binding differs')
            need(op['status'] == 'OWNER_UI_PUBLISHED_SHA_EXACT' and op['image_kind'] == 'illustration'
                 and op['granularity'] == 'base_vehicle' and op['actual_technical_codes_read'] is True
                 and op['card_fields_edited'] is False
                 and all(isinstance(op[k],str) and SHA_RE.fullmatch(op[k]) for k in ('selection_fingerprint','publication_fingerprint')),
                 'Actual Owner terminal codes/fingerprints required')
    capture_provenance = owner_capture_provenance(L,pins,withdrawn_ids)
    owner_docs = [ref(value, pins) for value in cfg['owner_publication_receipts']]
    need(len(owner_docs) == len(targets) and {o['item_id'] for o in owner_docs} == targets
         and all(o == ops[o['item_id']] for o in owner_docs), 'Every durable actual Owner receipt must exactly equal frozen ledger operation')
    old_media = {r['primary_image']['media_id'] for r in before.values() if r['primary_image']}
    need(not old_media & {o['media_id'] for o in ops.values()}, 'New bindings must use new registered media IDs')
    for value in cfg['additional_input_pins']:
        binary(value, pins)
    hp = path(cfg['public_helper']['path']); binary(cfg['public_helper'], pins)
    spec = importlib.util.spec_from_file_location('elecon_reviewed_anonymous_GET_helpers_only', hp)
    helper = importlib.util.module_from_spec(spec); spec.loader.exec_module(helper)
    need(helper.API == 'https://omaverstas.com/api/v1/catalogue', 'Reviewed public origin differs')
    stable(pins)
    return dict(cfg=cfg,L=L,b=b,c=c,plan=plan,groups=groups,assets=assets,ops=ops,targets=targets,core=core,
        core_gaps=core_gaps,protected=protected,before=before,before_details=before_details,kinds=kinds,
        native_checks=native_checks,lineage=lineage,call_count=len(calls),h=helper,pins=pins,
        owner_capture_provenance=capture_provenance,generation_grant_revocation_checks=revocation_checks,
        withdrawn_ids=withdrawn_ids,unpublished_scope_withdrawal_checks=withdrawal_checks,
        successful_call_checks=[dict(group_id=c['receipt']['group_id'],receipt=c['receipt_ref'],
            sha256=c['receipt']['sha256'],tool_payload_identity_checked=True,initial=c['initial'],
            selected=str(path(c['receipt_ref']['path'])) in accepted_calls) for c in calls])


def public_body(helper, url, label, locale, dimensions, recoveries):
    raw, receipt = helper.fetch(url, label, locale, recoveries)
    need(receipt['content_type'] == 'image/webp', 'Public derivative MIME differs')
    with Image.open(BytesIO(raw)) as im:
        im.load()
        need(im.format == 'WEBP' and list(im.size) == dimensions
             and im.convert('RGBA').getchannel('A').getextrema() == (255,255), 'Public WebP decode/size/opacity gate')
        need(not im.getexif() and not any(k.lower() in {'exif','xmp','xml:com.adobe.xmp'} for k in im.info), 'Public metadata refused')
        rgb = im.convert('RGB'); need(max(ImageStat.Stat(rgb).var) > 25, 'Blank/flat placeholder refused')
        receipt.update(decoded_format='WEBP',dimensions=list(im.size),opaque=True,no_exif=True,no_xmp=True,
                       decoded_pixel_sha256=sha(rgb.tobytes()))
    return receipt


def fresh_primary(image, operation, dimensions):
    need(image and image['media_id'] == operation['media_id'] and image['media_type'] == 'image/webp'
         and [image['width'],image['height']] == dimensions
         and image['content_kind'] == 'prototype_illustration' and image['prototype_granularity'] == 'base_vehicle',
         'Fresh actual primary image metadata differs')


def verify(x):
    """ROOT-only actual anonymous run after the sole gate is enabled. At most two workers."""
    need(FINAL_INPUTS_BOUND, 'HTTP gate remains False')
    h=x['h']; receipts=[]; recoveries=[]; census={}; references={}; bodies=[]; protected_checks=[]; withdrawn_checks=[]; N=len(x['targets'])
    for locale,key in [('ru','items_ru'),('en','items')]:
        raw, rr = h.paged('/items',locale,recoveries); receipts += rr
        rows = sorted(map(h.projection,raw),key=lambda row:row['id']); current = unique_rows(rows,'id','Fresh census '+locale)
        before = unique_rows(x['b']['global_public_census'][key],'id','Before census '+locale)
        need(len(current) == 4045 and set(current) == set(before), 'Global public UUID set changed')
        for uid, old in before.items():
            after=current[uid]
            if uid not in x['targets']:
                need(after == old, 'Out-of-scope fields/timestamps/primary changed: '+uid+' '+locale)
            else:
                need(stable_fields(after) == stable_fields(old), 'Target list stable fields/timestamps changed: '+uid+' '+locale)
                fresh_primary(after['primary_image'],x['ops'][uid],[960,640])
        need(sum(bool(row['primary_image']) for row in rows) == 1708+N
             and all(current[uid]['primary_image'] for uid in x['core']), 'Final image count/core62 completion differs')
        census[key]=rows
        print(json.dumps(dict(phase='CENSUS_LOCALE_VERIFIED',locale=locale,items=4045,new_bindings=N)),flush=True)
    for locale in ('ru','en'):
        for endpoint in ('brands','scales','series','manufacturers'):
            raw, rr = h.paged('/'+endpoint,locale,recoveries); receipts += rr
            current=unique_rows(raw,'id','Fresh references'); old=unique_rows(x['b']['public_references'][endpoint+'_'+locale],'id','Before references')
            need(set(current) == set(old) and all({k:current[uid][k] for k in row} == row for uid,row in old.items()),
                 'Public reference fields/counts changed: '+endpoint+' '+locale)
            references[endpoint+'_'+locale]=[{k:v for k,v in row.items() if k != 'logo_url'} for row in raw]
    listed_by_locale={loc:{row['id']:row for row in census[key]} for loc,key in [('ru','items_ru'),('en','items')]}
    def target(pair):
        uid, locale=pair; listed=listed_by_locale[locale][uid]
        gallery,r1=h.get_json('/items',locale,dict(manufacturer_id=listed['manufacturer_id'],q=listed['name'],page=1,page_size=100),recoveries)
        found=[row for row in gallery['items'] if row['id'] == uid]
        need(len(found) == 1 and h.projection(found[0]) == listed, 'Fresh gallery JSON differs: '+uid+' '+locale)
        gb=public_body(h,found[0]['primary_image']['url'],'Gallery '+uid,locale,[960,640],recoveries)
        detail,r2=h.get_json('/items/'+uid,locale,None,recoveries); projected=h.projection(detail)
        prior=x['before_details'][(uid,locale)]
        # Preserve DETAIL aliases and every other stable detail field against actual BEFORE DETAIL.
        need(stable_fields(projected) == stable_fields(prior), 'Fresh detail fields/aliases/timestamps differ from before detail: '+uid+' '+locale)
        fresh_primary(projected['primary_image'],x['ops'][uid],[1536,1024])
        normalized_image=dict(projected['primary_image']); normalized_image['width']=960; normalized_image['height']=640
        need(normalized_image == listed['primary_image'], 'Gallery/detail exact media metadata differs beyond derivative dimensions')
        db=public_body(h,detail['primary_image']['url'],'Detail '+uid,locale,[1536,1024],recoveries)
        return dict(item_id=uid,group_id=x['ops'][uid]['group_id'],locale=locale,media_id=x['ops'][uid]['media_id'],
            gallery=gb,detail=db,list_aliases_observed=listed['aliases'],detail_aliases_before=prior['aliases'],
            detail_aliases_observed=projected['aliases'],prepublication_detail_fields_aliases_timestamps_exact=True),[r1,r2]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for row, rr in pool.map(target,[(uid,loc) for uid in sorted(x['targets']) for loc in ('ru','en')]):
            bodies.append(row); receipts += rr
            if len(bodies) % 40 == 0:
                print(json.dumps(dict(phase='TARGET_LOCALES_VERIFIED',completed=len(bodies),total=2*N)),flush=True)
    # The 5 protected core cards also have real prepublication DETAIL snapshots: compare JSON,
    # without claiming a public-original download or rereading every old site's image body.
    def protected_detail(pair):
        uid, locale=pair; doc,rr=h.get_json('/items/'+uid,locale,None,recoveries); projected=h.projection(doc)
        need(projected == x['before_details'][(uid,locale)], 'Protected core before-detail projection changed: '+uid+' '+locale)
        return dict(item_id=uid,locale=locale,prepublication_detail_projection_exact=True),rr
    with ThreadPoolExecutor(max_workers=2) as pool:
        for row, rr in pool.map(protected_detail,[(uid,loc) for uid in sorted(x['protected']) for loc in ('ru','en')]):
            protected_checks.append(row); receipts.append(rr)
    def withdrawn_detail(pair):
        uid,locale=pair; doc,rr=h.get_json('/items/'+uid,locale,None,recoveries); projected=h.projection(doc)
        need(projected==x['before_details'][(uid,locale)] and projected['primary_image'] is None,
             'Withdrawn unpublished MiniGrad before-detail fields/aliases/timestamps or empty primary changed: '+locale)
        return dict(item_id=uid,locale=locale,prepublication_detail_projection_exact=True,primary_image_remains_null=True),rr
    with ThreadPoolExecutor(max_workers=2) as pool:
        for row,rr in pool.map(withdrawn_detail,[(uid,loc) for uid in sorted(x['withdrawn_ids']) for loc in ('ru','en')]):
            withdrawn_checks.append(row);receipts.append(rr)
    need(len(bodies) == 2*N and len(protected_checks) == 10 and len(withdrawn_checks)==2,
         'Fresh target/protected/withdrawn detail coverage incomplete')
    for uid in x['targets']:
        pair=[v for v in bodies if v['item_id'] == uid]
        need(len(pair) == 2 and all(pair[0][role]['sha256'] == pair[1][role]['sha256']
             and pair[0][role]['decoded_pixel_sha256'] == pair[1][role]['decoded_pixel_sha256'] for role in ('gallery','detail')),
             'RUEN derivative identity differs: '+uid)
    for role in ('gallery','detail'):
        by_group={gid:{v[role]['decoded_pixel_sha256'] for v in bodies if v['group_id'] == gid} for gid in x['groups']}
        need(all(len(hashes) == 1 for hashes in by_group.values()), 'Shared asset must produce same decoded pixels per role')
        need(len({next(iter(v)) for v in by_group.values()}) == len(by_group), 'Different groups share duplicate/placeholder decoded bodies')
    stable(x['pins'])
    return dict(schema='ELECON_IMAGE_FINAL_PUBLIC_V1',status='PASS_PUBLIC_SCOPE',total_current_items=4045,
        core_card_count=62,core_final_image_count=62,core_final_image_gaps=[],new_primary_media_bindings=N,
        baseline_primary_media=1708,final_primary_media=1708+N,accepted_asset_groups=len(x['assets']),
        accepted_new_generation_groups=sum(v == 'new_generation' for v in x['kinds'].values()),
        accepted_existing_original_groups=sum(v == 'existing_registered_original' for v in x['kinds'].values()),
        actual_generation_call_count=x['call_count'],actual_successful_tool_payload_checks=x['successful_call_checks'],
        unobserved_failed_tool_schema_accepted=False,old1708_primary_bindings_exact_RU_EN=True,
        nonselected_original_canonical_dependency_error_preserved_with_exact_supplement=True,
        preexisting_baseline_primary_images_replaced=0,within_batch_corrective_UI_publications=0,
        unique_final_new_primary_targets=N,total_actual_media_UI_publications=N,
        actual_Owner_capture_provenance=x['owner_capture_provenance'],
        generation_grant_revocation_checks=x['generation_grant_revocation_checks'],
        unpublished_scope_withdrawal_checks=x['unpublished_scope_withdrawal_checks'],
        withdrawn_unpublished_target_ids=sorted(x['withdrawn_ids']),withdrawn_unpublished_detail_checks=withdrawn_checks,
        withdrawn_unpublished_targets_remain_empty_RU_EN=True,
        source_proposal_positive_count_preserved_as_history=20,final_accepted_outside_target_count=len(x['targets']-x['core_gaps']),
        mutation_scope_qualification='Only baseline-empty adopted targets receive new primary images. All1708 preexisting primaries and all card fields/timestamps preserved; no within-batch replacement authority is implied.',
        all_UUIDs_and_list_projection_fields_timestamps_preserved=True,
        all_target_and_protected_core_prepublication_detail_fields_aliases_timestamps_preserved=True,
        withdrawn_unpublished_prepublication_detail_fields_aliases_timestamps_preserved=True,
        detail_aliases_pre_batch_preservation_claim=True,
        public_field_preservation_scope='ALL4045_BASELINE_RUEN_LIST_PROJECTION_FIELDS_TIMESTAMPS_AND_OLD1708_PRIMARIES;TARGETS_PLUS5_PROTECTED_CORE_PLUS1_WITHDRAWN_UNPUBLISHED_RUEN_BEFORE_DETAIL_FIELDS_ALIASES_TIMESTAMPS',
        all_4045_prepublication_DETAIL_projection_preservation_claim=False,
        shared_asset_decoded_body_identity_checked=True,distinct_groups_decoded_body_uniqueness_checked=True,
        native_checks=x['native_checks'],existing_original_lineage_checks=x['lineage'],new_binding_targets=sorted(x['targets']),
        extra_cross_targets=sorted(x['targets']-x['core_gaps']),global_public_census=census,public_references=references,
        detail_and_gallery_body_checks=bodies,protected_core_detail_checks=protected_checks,request_receipts=receipts,
        transport_recoveries=recoveries,JSON_GET_count=len(receipts),decoded_WebP_body_GET_count=2*len(bodies),
        total_successful_GET_count=len(receipts)+2*len(bodies),timestamp_changes_count=0,
        original_byte_identity_scope='LOCAL_CURRENT_ORIGINAL_AND_ACTUAL_OWNER_SHA_NOT_PUBLIC_ORIGINAL_DOWNLOAD',
        auth_or_cookies_used=False,signed_urls_persisted=False,production_mutations=False,atomic_database_snapshot_claim=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('binding','ledger'):
        parser.add_argument('--'+key,type=Path,required=True); parser.add_argument('--'+key+'-sha',required=True)
    parser.add_argument('--local-only',action='store_true'); parser.add_argument('--output',type=Path); args=parser.parse_args()
    need(args.local_only or FINAL_INPUTS_BOUND, 'HTTP gate remains False')
    x=local_inputs(args.binding,args.binding_sha,args.ledger,args.ledger_sha)
    if args.local_only:
        print(json.dumps(dict(status='PASS_LOCAL_ACTUAL_INPUTS_ONLY',HTTP_requests=0,targets=len(x['targets']),
                             groups=len(x['assets']),calls=x['call_count']))); return
    need(args.output is not None and not args.output.exists() and args.output.resolve().is_relative_to(W), 'Exclusive work output required')
    started=now(); output=verify(x)
    output.update(started_at_utc=started,completed_at_utc=now(),baseline_sha256=BASELINE_SHA,binding_sha256=args.binding_sha,
        frozen_ledger_sha256=args.ledger_sha,verification_code_sha256=x['pins'][str(Path(__file__).resolve())],input_pins=x['pins'])
    stable(x['pins'])
    with args.output.open('xb') as stream:
        stream.write((json.dumps(output,ensure_ascii=False,indent=2)+'\n').encode())
    print(json.dumps({k:output[k] for k in ('status','new_primary_media_bindings','accepted_asset_groups','actual_generation_call_count','final_primary_media')}))


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError,KeyError,ValueError,TypeError,OSError,StopIteration) as error:
        raise SystemExit('VERIFICATION_REFUSED: '+str(error)) from None
