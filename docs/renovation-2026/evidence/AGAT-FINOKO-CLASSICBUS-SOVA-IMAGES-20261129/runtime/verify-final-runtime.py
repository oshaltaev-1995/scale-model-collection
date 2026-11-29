#!/usr/bin/env python3
"""NEXT4 image-only verifier DRAFT; no actual final proof until ROOT binds final inputs. No HTTP on import; root enables sole gate after final pins.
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
BASELINE_SHA = '640fa5afee435774927ec5a8dc4c08df89fd804379dd8baf92a24e449c78f7f3'
CONTRACT_SHA = 'af9eac885717a6e73c76ca49bd5a9b34674c3cb1f25bb74867580c51e65c21cb'
HELPER_SHA = 'd581d9f79cab8671f3f6b91e89f87e2dc718e2601c093bf8ee2daa18d2afa11b'
STANDARD_SHA = 'b171d79ba72e40b4f0a85ccccff3946feb7883127c4dd6e907f81d360b97edda'
STANDARD_SOURCE_SHA = 'e219b06dd364957a93bb0e1a30bcb6e3982359ea73d4c8688ed7230111bf0939'
ROOT_SUPPORT_SHA = '22058b330bdf3d6d4fcd46d5d21904f4416903cd640538d32d5bdbd963444b01'
CORRECTION_HELPER_SHA = '136c4d26cfe0194b4ca54c53b61761db6a127f3ef8a77e09fe36ea64068be391'
ERRATUM_SHA = '624fa21cc23ab62a8a257f4505e7996dd967fc1b80fe6662894cffef1334db20'
CORRECTED_260_ADOPTION_SHA = '0db624b5174d84f9910c04ba48f881a1b6451e478f32cac3af084c3d2f9808f1'
CORRECTION_HISTORY_SHA = 'ddd6338ad6dd48f260baafd60c9797066dfde03bf14dc0043a789612b4c1eb45'
INCORRECT_260_SHA = '16ee78e7294210c101c8da136406a1dc175938055cd5b1a7c6972896b96822ff'
CORRECTED_260_SHA = '8062e5809a71424ad83189023af94536b1f29e85c920d8cedb106012a469b5be'
LEGACY_260_PLAN_SHA = 'bf592b600db5457b2f96cc772016df2fd9e1a2dd0b286d3f946f6904b925c3b6'
LEGACY_AGAT_PLAN_SHA = 'c2af76a47558c4f9f52c19bdf3b99db6a572f6d7940de66c23f0e18a4a2b6c40'
LEGACY_AGAT_GO_SHAS = {'cc7585dc5ee2d48d904f3dd080cf4bc222656ef45b4b6133c23fe31b95bc55b3',
                       'f04e4d57e6bbf58179bfabca8eaaccbb1b30d2937b572b0acce6e152bbaaf7c1'}
LEGACY_260_GO_SHAS = {'50be1456587192b326bf83f7cc66b572e13bb8a93fe92a60e06f290fa5726bd5',
                      '26c402757689bbfa6e5070233bf333ff144e1f8bf6d7550562a024c1edc8dfaa'}
RECOVERED_ZIS155_RECEIPT_SHA = '81a37117078fcde4e534924ccf03f955e8cac8b6b958a849922462ebc8d99e43'
CORE_SCOPE_SHA = '775bd5f5b191b83e53da8ff660efbf3d6f2395877668cee699f7cc9370d30edf'
CORE_DETAIL_SHA = 'cb8ae21b7dc8cfb163fac8e5f26a676240924c314bbfe71d3ff6b2f81d301aff'
OUTSIDE_DETAIL_SHA = 'b90675bee8f202965bcc0c3cd96c31e1309535f23049cf0bf4f9ef9767845080'
OUTSIDE_REVIEW_SHA = 'ffd1743d2eb52816f28909131438d38f07fe37ba1895b945a44056af03509e96'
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


def final_scope_adoption(value, asset, initial_doc, final_targets, pins):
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
    need(doc['outside_review_ref']['sha256'] == OUTSIDE_REVIEW_SHA, 'Scope extension outside-review pin differs')
    binary(doc['outside_review_ref'], pins)
    return doc


def operation_codes(operation):
    return [operation[k] for k in ('item_id', 'media_id', 'original_sha256',
                                   'selection_fingerprint', 'publication_fingerprint')]


def within_batch_corrections(cfg, ledger, before, targets, groups, pins):
    """Exactly the documented sixteen current-batch260 repairs; never an old1498 replacement waiver."""
    need(cfg['within_batch_correction_authority']['sha256'] == ERRATUM_SHA
         and same_ref(cfg['within_batch_correction_authority'], ledger['within_batch_correction_authority'])
         and cfg['within_batch_correction_helper']['sha256'] == CORRECTION_HELPER_SHA
         and cfg['within_batch_corrected_adoption']['sha256'] == CORRECTED_260_ADOPTION_SHA,
         'Reviewed correction authority/helper/adoption pins required')
    binary(cfg['within_batch_correction_helper'], pins)  # Pin only: NEVER import mutation-capable helper.
    err = ref(cfg['within_batch_correction_authority'], pins)
    need(err['schema'] == 'ROOT_FACTUAL_ERRATUM_AND_WITHIN_BATCH_IMAGE_CORRECTION_AUTHORITY'
         and err['status'] == 'ROOT_CONFIRMED_REQUIRES_CORRECTION'
         and err['group_id'] == 'NEXT4-IK260-FOUR-FOLD'
         and err['incorrect_selected_native_sha256'] == INCORRECT_260_SHA
         and err['ROOT_FULL_recount'] is True
         and err['correct_source_count'] == {'driver_bay': 1, 'LEFT_main_salon_bays_AFTER_driver': 6}
         and all(err[k] is True for k in ('replaces_only_new_images_published_during_this_batch',
                 'preexisting_baseline_1498_images_protected', 'no_card_field_edits',
                 'previous_control_documents_remain_immutable')), 'Exact factual six-bay erratum differs')
    repair_ids = ids(err['target_ids']); gid = err['group_id']
    need(len(repair_ids) == 16 and repair_ids <= targets and repair_ids <= ids(groups[gid]['target_ids'])
         and all(before[u]['primary_image'] is None for u in repair_ids),
         'Only exact sixteen first-baseline-empty current-batch targets may be repaired')
    binary(err['actual_primary_source'], pins)
    prior_asset = err['prior_accepted_asset']; prior_root = ref(prior_asset['root_adoption'], pins)
    need(prior_root == {k: v for k, v in prior_asset.items() if k != 'root_adoption'}
         and ids(prior_root['target_ids']) == repair_ids and prior_root['sha256'] == INCORRECT_260_SHA,
         'Original accepted tuple must remain byte-bound chronology, not rewritten proof')
    need(ledger['superseded_asset_adoptions'] == [prior_asset], 'Exact superseded asset history required')
    corrected_root = ref(cfg['within_batch_corrected_adoption'], pins)
    asset = ledger['accepted_assets'][gid]
    need(same_ref(asset['root_adoption'], cfg['within_batch_corrected_adoption'])
         and corrected_root['sha256'] == asset['sha256'] == CORRECTED_260_SHA
         and ids(corrected_root['target_ids']) == repair_ids
         and same_ref(corrected_root['supersedes_root_adoption'], prior_asset['root_adoption'])
         and same_ref(corrected_root['within_batch_correction_authority'], cfg['within_batch_correction_authority'])
         and stamp(err) <= stamp(corrected_root), 'Current corrected adoption/erratum lineage differs')
    old_refs = err['prior_actual_owner_publication_receipts']
    need(isinstance(old_refs, list) and len(old_refs) == 16
         and len({str(path(v['path'])) for v in old_refs}) == 16, 'Exactly sixteen immutable prior Owner receipts required')
    old = unique_rows([ref(v, pins) for v in old_refs], 'item_id', 'Prior incorrect current-batch Owner receipts')
    old_refs_by_id = {ref(v, pins)['item_id']: v for v in old_refs}
    need(set(old) == repair_ids, 'Erratum/prior Owner sixteen target union differs')
    repair_refs = ledger['within_batch_image_corrections']
    need(isinstance(repair_refs, list) and len(repair_refs) == 16
         and len({str(path(v['path'])) for v in repair_refs}) == 16
         and type(ledger['within_batch_replacements_count']) is int
         and ledger['within_batch_replacements_count'] == 16,
         'Final sixteen corrective UI publications are not yet all durable; no partial completion accepted')
    repairs = unique_rows([ref(v, pins) for v in repair_refs], 'item_id', 'Corrective actual Owner receipts')
    need(set(repairs) == repair_ids, 'Corrective Owner receipt target union differs')
    need(cfg['within_batch_correction_history']['sha256'] == CORRECTION_HISTORY_SHA,
         'Actual sixteen-operation completion history is mandatory')
    history = ref(cfg['within_batch_correction_history'], pins)
    need(history['schema'] == 'ROOT_WITHIN_BATCH_CORRECTION_HISTORY_COMPLETE'
         and history['status'] == 'ALL_SIXTEEN_OWNER_UI_TERMINAL_CODES_SHA_VERIFIED'
         and history['group_id'] == gid and ids(history['target_ids']) == repair_ids
         and history['selected_sha256'] == CORRECTED_260_SHA
         and same_ref(history['selected_adoption'], cfg['within_batch_corrected_adoption'])
         and same_ref(history['factual_erratum'], cfg['within_batch_correction_authority'])
         and {(str(path(v['path'])), v['sha256']) for v in history['correction_receipts']}
             == {(str(path(v['path'])), v['sha256']) for v in repair_refs}
         and len(history['correction_receipts']) == history['operations_count'] == 16
         and history['additional_unique_bindings'] == history['baseline_1498_images_replaced'] == 0
         and history['original_owner_receipts_unchanged'] is True
         and history['card_fields_edited'] is False, 'Actual correction completion/history tuple differs')
    old_media = {r['primary_image']['media_id'] for r in before.values() if r['primary_image']}
    for uid, op in repairs.items():
        previous = old[uid]
        need(previous['group_id'] == gid and previous['original_sha256'] == previous['actual_owner_original_sha256'] == INCORRECT_260_SHA
             and previous['actual_owner_original_sha_verified'] is True
             and previous['status'] == 'OWNER_UI_PUBLISHED_SHA_EXACT'
             and previous['actual_technical_codes_read'] is True and previous['card_fields_edited'] is False,
             'Original current-batch Owner receipt is not the actual incorrect published tuple')
        need(op == ledger['media'][uid] and op['group_id'] == gid
             and op['original_sha256'] == op['actual_owner_original_sha256'] == CORRECTED_260_SHA
             and op['actual_owner_original_sha_verified'] is True
             and op['within_batch_correction'] is True
             and op['not_a_preexisting_baseline_image_replacement'] is True
             and same_ref(op['prior_owner_receipt'], old_refs_by_id[uid])
             and same_ref(op['factual_erratum'], cfg['within_batch_correction_authority'])
             and op['prior_codes'] == operation_codes(previous)
             and op['new_codes'] == operation_codes(op), 'Exact old-to-new actual Owner terminal tuple differs')
        need(op['media_id'] != previous['media_id'] and op['media_id'] not in old_media
             and previous['media_id'] not in old_media
             and op['selection_fingerprint'] != previous['selection_fingerprint']
             and op['publication_fingerprint'] != previous['publication_fingerprint']
             and stamp(previous) <= stamp(err) <= stamp(corrected_root) <= stamp(op),
             'Corrective UI chronology/new media/fingerprints or protected baseline boundary differs')
    need(len({v['media_id'] for v in old.values()}) == 16
         and len({v['media_id'] for v in repairs.values()}) == 16
         and not {v['media_id'] for v in old.values()} & {v['media_id'] for v in repairs.values()},
         'Sixteen old and sixteen corrected registered-media identities must be distinct')
    need(ledger['existing_images_replaced'] == 0
         and ledger['existing_images_replaced_counter_scope'] == 'Only images present in immutable globalbefore1498; zero. Separate within_batch_replacements_count truthfully counts these corrective UI publications.',
         'Zero preexisting1498 replacements must not hide the separate current-batch correction count')
    return dict(group_id=gid,correction_authority=cfg['within_batch_correction_authority'],
        helper_pin=cfg['within_batch_correction_helper'],corrected_adoption=cfg['within_batch_corrected_adoption'],
        target_ids=sorted(repair_ids),operation_count=16,baseline_1498_replacements=0,
        old_native_sha256=INCORRECT_260_SHA,corrected_native_sha256=CORRECTED_260_SHA,
        immutable_prior_owner_receipts=old_refs,actual_corrective_owner_receipts=repair_refs,
        completed_history=cfg['within_batch_correction_history'],
        within_batch_replacements_count_separate_from_unique_final_targets=True)


def capture_tuple(row):
    need(isinstance(row, dict) and 'group_id' in row and 'codes' in row
         and isinstance(row['codes'], list) and len(row['codes']) == 5
         and all(isinstance(v, str) for v in row['codes']), 'Actual five-code Owner record required')
    correction = 'prior_codes' in row
    expected = {'group_id', 'codes'} | ({'prior_codes'} if correction else set())
    need(set(row) in (expected, expected | {'kind'}), 'Unobserved Owner marker row keys')
    if 'kind' in row:
        need(row['kind'] == ('within_batch_correction' if correction else 'initial'), 'Owner capture kind differs')
    if correction:
        need(isinstance(row['prior_codes'], list) and len(row['prior_codes']) == 5
             and all(isinstance(v, str) for v in row['prior_codes']), 'Corrective previous five-code tuple required')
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
    markers = [('ROOT_ACTUAL_OWNER_RECEIPTS_JSON=', False), ('ROOT_ACTUAL_OWNER_REPLACEMENTS_JSON=', True)]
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
                need(('prior_codes' in row) == corrective, 'Owner marker/corrective tuple kind differs')
                parsed.append(row)
    need(parsed, 'No exact actual Owner marker found in the pinned function_call_output')
    return parsed


def owner_capture_provenance(ledger, correction, pins):
    """Actual record SHA/offset check including the one preserved incomplete multi-marker capture."""
    capture_refs = ledger['owner_ui_capture_refs']
    need(isinstance(capture_refs, list) and capture_refs
         and len({str(path(v['path'])) for v in capture_refs}) == len(capture_refs), 'Distinct actual Owner output captures required')
    capture_shas = {value['sha256'] for value in capture_refs}
    if '25e89e2e4b7001b21bd3906b3257448ae0ac9a79d108db5a016d78989c908961' in capture_shas:
        need('39fd3fb70c79f6a1b4fc2dc5e1d1296201b1a7441de246644f150c36e6a73cf4' in capture_shas,
             'Preserved incomplete multi-marker capture requires its exact complete recovery witness')
    allowed = {(o['group_id'], *operation_codes(o)) for o in ledger['media'].values()}
    prior_by_id = {}
    for value in correction['immutable_prior_owner_receipts']:
        operation = ref(value, pins); prior_by_id[operation['item_id']] = operation
        allowed.add((operation['group_id'], *operation_codes(operation)))
    observed = set(); count = 0; checks = []
    for value in capture_refs:
        doc = ref(value, pins)
        need(doc['schema'] in {'ROOT_ACTUAL_CUA_OUTPUT_CAPTURE', 'ROOT_ACTUAL_CUA_MULTI_MARKER_RECOVERY'}
             and doc['status'] == 'ACTUAL_VISIBLE_OWNER_CODES_TRANSFERRED'
             and SHA_RE.fullmatch(doc['source_record_sha256'])
             and isinstance(doc['actual_tool_call_id'], str) and doc['actual_tool_call_id'],
             'Actual CUA output capture identity differs')
        actual_rows = bounded_actual_output_record(doc)
        actual = [capture_tuple(row) for row in actual_rows]
        captured_rows = doc['actual_visible_code_records']; captured = [capture_tuple(row) for row in captured_rows]
        if captured != actual:
            need(value['sha256'] == '25e89e2e4b7001b21bd3906b3257448ae0ac9a79d108db5a016d78989c908961'
                 and doc['actual_tool_call_id'] == 'call_18baac006a524e549e1487728b0a9327'
                 and len(captured) == 1 and len(actual) == 4 and captured == actual[:1],
                 'Only the pinned historical one-of-four incomplete capture may differ; it is not final union proof')
        if doc['schema'] == 'ROOT_ACTUAL_CUA_MULTI_MARKER_RECOVERY':
            need(value['sha256'] == '39fd3fb70c79f6a1b4fc2dc5e1d1296201b1a7441de246644f150c36e6a73cf4'
                 and captured == actual and len(captured) == 4
                 and any(path(v['path']) == path(doc['supersedes_incomplete_parse_only'])
                         and v['sha256'] == '25e89e2e4b7001b21bd3906b3257448ae0ac9a79d108db5a016d78989c908961'
                         for v in capture_refs), 'Exact actual multi-marker recovery and retained earlier capture required')
        for row in actual_rows:
            item = capture_tuple(row)
            need(item in allowed, 'Actual captured Owner tuple outside current or specifically retained superseded scope')
            if 'prior_codes' in row:
                uid = row['codes'][0]
                need(uid in prior_by_id and row['prior_codes'] == operation_codes(prior_by_id[uid])
                     and row['codes'] == operation_codes(ledger['media'][uid]),
                     'Actual corrective output prior/current code pair differs')
            observed.add(item)
        count += len(captured)
        checks.append(dict(capture_sha256=value['sha256'],source_record_sha256=doc['source_record_sha256'],
            source_byte_offset=doc['source_byte_offset'],actual_tool_call_id=doc['actual_tool_call_id'],
            exact_record_SHA_and_actual_marker_checked=True,captured_rows=len(captured),actual_marker_rows=len(actual)))
    need(observed == allowed, 'Every final and sixteen explicitly superseded Owner tuple needs actual output marker coverage')
    return dict(capture_file_count=len(capture_refs),captured_record_count_including_retained_overlap=count,
        distinct_actual_Owner_tuples=len(observed),all_current_and_superseded_tuples_covered=True,
        bounded_actual_output_record_checks=checks,whole_private_session_replay_claim=False,
        duplicate_chronological_capture_rows_are_not_additional_UI_publications=True)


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


def group_in_plan(plan_ref, gid, scope, pins, actual_GO_sha):
    """An immutable incremental plan, not the mutable ledger, authorized the call."""
    doc = ref(plan_ref, pins)
    if plan_ref['sha256'] == LEGACY_AGAT_PLAN_SHA:
        # This exact first plan predates its literal root_work_contract ref. Both actual
        # GO/seal contract hashes are checked by produced_calls before this function.
        need(gid == 'NEXT4-GAZ3221-EARLY' and actual_GO_sha in LEGACY_AGAT_GO_SHAS
             and 'root_work_contract' not in doc
             and doc['schema'] == 'NEXT4_INCREMENTAL_ROOT_POSITIVE_GROUP_ADOPTION'
             and doc['status'] == 'ONE_POSITIVE_GROUP_REVIEWED_BATCH_BUS_GROUPING_PENDING'
             and len(doc['groups']) == 1
             and doc['final_batch_target_union_claim'] is False
             and type(doc['all_other_group_generation_calls_authorized']) is int
             and doc['all_other_group_generation_calls_authorized'] == 0,
             'Only exact original Agat plan/two GO documents may lack a direct contract ref')
        need(doc['root_core_scope']['sha256'] == CORE_SCOPE_SHA
             and doc['core_detail_baseline']['sha256'] == CORE_DETAIL_SHA
             and doc['global_before_generation_family_screen']['sha256']
                 == '27cb7f18b6255c121e0d82135ba987a1f3babf03325f91e615cd85a848c922bb',
             'Original Agat literal core/detail/global grouping authority differs')
        for key in ('root_core_scope', 'core_detail_baseline', 'global_before_generation_family_screen'):
            binary(doc[key], pins)
        factual = doc['groups'][0]['root_factual_body_adoption']
        need(factual['sha256'] == 'fbec477d2dac685fb6c8838ab5840bc7ff5ab5351df7cfc330e6cfd091e7515d',
             'Exact original Agat ROOT body-facts adoption differs')
        binary(factual, pins)
    else:
        need(doc['root_work_contract']['sha256'] == CONTRACT_SHA, 'Incremental plan authority differs')
        binary(doc['root_work_contract'], pins)
    matches = [g for g in doc['groups'] if g['group_id'] == gid]
    need(len(matches) == 1 and ids(matches[0]['target_ids']) == scope, 'Exact initial group plan/scope differs')
    if 'kind' not in matches[0]:
        need(plan_ref['sha256'] == LEGACY_260_PLAN_SHA and gid == 'NEXT4-IK260-FOUR-FOLD'
             and actual_GO_sha in LEGACY_260_GO_SHAS,
             'Missing incremental kind allowed only for the exact historical260 plan and two actual GO documents')
    else:
        need(matches[0]['kind'] == 'new_generation', 'Incremental generated group kind differs')
    return doc


def produced_calls(ledger, groups, pins):
    """Only observed successful C/A receipt schemas; unobserved tool failures refuse."""
    calls = []; grants = set(); produced = {}; seal_paths = set(); output_paths = set()
    entries = ledger['generation_attempts']
    need(isinstance(entries, list) and entries
         and len(entries) == len({str(path(r['path'])) for r in entries}), 'Distinct actual call receipts required')
    for entry in entries:
        a = ref(entry, pins); gid = a['group_id']
        need(a.get('status') == 'GENERATED_PENDING_ROOT_AND_INDEPENDENT_QA',
             'Unobserved failed/other tool-attempt schema: explicit ROOT adapter review required')
        need(gid in groups and groups[gid]['kind'] == 'new_generation', 'Produced call outside final generated groups')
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
        if 'recovery_status' in a:
            recovery = a['recovery']
            need(recovery['generation_retry_performed'] is False
                 and type(recovery['new_calls_during_recovery']) is int
                 and recovery['new_calls_during_recovery'] == 0,
                 'Recovered successful call cannot conceal another tool invocation')
            if a['recovery_status'] == 'RECOVERED_ORIGINAL_LOG_TOOL_PAYLOAD_NATIVE_AND_MASTER_IDENTICAL_NO_RETRY':
                need(entry['sha256'] == RECOVERED_ZIS155_RECEIPT_SHA and gid == 'NEXT4-ZIS155'
                     and digest == 'a2e1ef4112e91760fdcf01bf023f5c8f648258eac990c346142d8dcc612e2371'
                     and a['recovery_reviewer_FULL_viewed_actual_output'] is True,
                     'Recovered original-log shape is restricted to the exact observed ZIS155 successful receipt')
                evidence = [v for v in recovery['source_evidence'] if v['ordinal'] == 27035]
                need(len(evidence) == 1 and evidence[0]['type'] == 'custom_tool_call_output'
                     and evidence[0]['raw_jsonl_line_sha256'] == 'f31e41763a8a19b3d023f96b2a12e693715eec260f4e3cfbc4be867bac5c105b'
                     and evidence[0]['timestamp'] == a['actual_tool_success_at_utc'],
                     'Actual original successful payload provenance differs')
            else:
                need(a['recovery_status'] == 'RECOVERED_PRODUCED_NATIVE_CONFIRMED_NO_RETRY',
                     'Unobserved recovery schema requires ROOT review; never infer a failed call')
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
        need(authority['root_work_contract_sha256'] == CONTRACT_SHA
             and seal['root_work_contract_sha256'] == CONTRACT_SHA
             and authority['foreign_conditioning_pixels'] == seal['foreign_conditioning_pixels'] == 0,
             'ROOT GO/precall contract or foreign-input boundary differs')
        need(seal['group_id'] == gid and path(seal['arguments_path']) == path(a['arguments_path'])
             and seal['arguments_sha256'] == a['arguments_sha256'], 'Exact precall argument seal differs')
        need(path(seal['rootGO_ref']) == path(a['rootGO_ref'])
             and seal['rootGO_sha256'] == a['rootGO_sha256'], 'Precall ROOT GO differs')
        counts = [seal[k] for k in ('call_count_authorized_this_seal', 'call_count_authorized',
                                   'authorized_calls', 'calls_authorized') if k in seal]
        need(counts and all(type(v) is int and v == 1 for v in counts), 'Exactly one call per actual precall seal')
        scope = ids(a['target_ids'])
        need(scope == ids(seal['target_ids']) and scope <= ids(groups[gid]['target_ids']),
             'Produced initial scope is not within final ROOT scope')
        plan_ref = seal['root_positive_group_adoption']
        need(same_ref(plan_ref, authority['root_positive_group_adoption']), 'GO/precall immutable plan differs')
        initial_plan = group_in_plan(plan_ref, gid, scope, pins, a['rootGO_sha256'])
        if 'root_positive_group_adoption' in a:
            need(same_ref(a['root_positive_group_adoption'], plan_ref), 'Produced receipt plan differs')
        matches = [(i, row) for i, row in enumerate(authority['rows'])
                   if row['group_id'] == gid and path(row['arguments_path']) == path(a['arguments_path'])
                   and row['arguments_sha256'] == a['arguments_sha256']]
        need(len(matches) == 1, 'Exactly one ROOT GO row must match actual arguments'); index, row = matches[0]
        need(ids(row['target_ids']) == scope, 'ROOT GO target tuple differs')
        initial = authority['status'] == 'ROOT_AUTHORIZED_BUILTIN_INITIAL_CALLS_ONLY'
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
        if initial:
            need(authority['conditioning_mode'] == 'FRESH_TEXT_ONLY' and not inputs, 'Initial call must use zero conditioning images')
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
         and b['final_primary_media'] == 1498, 'Actual preceding public NET baseline required')
    before_by_locale = {loc: unique_rows(b['global_public_census'][key], 'id', 'Baseline '+loc)
                        for loc, key in [('ru', 'items_ru'), ('en', 'items')]}
    before = before_by_locale['en']
    need(len(before) == len(before_by_locale['ru']) == 4045 and set(before) == set(before_by_locale['ru']), 'Baseline RUEN UUID coverage differs')
    need(all(sum(bool(row['primary_image']) for row in rows.values()) == 1498
             for rows in before_by_locale.values()), 'Baseline image count differs')
    need(c['baseline']['sha256'] == BASELINE_SHA and c['core_scope']['sha256'] == CORE_SCOPE_SHA
         and c['site_items_before'] == 4045 and c['site_primary_images_before'] == 1498,
         'Actual NEXT4 root contract differs')
    scope_doc = ref(c['core_scope'], pins)
    core = ids(scope_doc['core_ids']); core_gaps = ids(scope_doc['core_gap_ids']); protected = ids(scope_doc['protected_core_ids'])
    need(len(core) == c['core_count'] == scope_doc['core_count'] == 172
         and len(core_gaps) == c['core_gaps_before'] == scope_doc['core_gaps_before'] == 160
         and len(protected) == c['protected_core_count'] == 12
         and core_gaps | protected == core and not core_gaps & protected, 'Core172/gaps160/protected12 partition differs')
    need(all(before[u]['primary_image'] is None for u in core_gaps)
         and all(before[u]['primary_image'] for u in protected), 'Core baseline image states differ')
    need(cfg['outside_physical_review']['sha256'] == OUTSIDE_REVIEW_SHA, 'Reviewed all90 physical outcome pin differs')
    outside = ref(cfg['outside_physical_review'], pins)
    outside_rows = unique_rows(outside['rows'], 'target_id', 'Outside90 physical review')
    allowed_extras = {u for u, row in outside_rows.items() if row['decision'] == 'QUALIFIED_COMPATIBLE_PENDING_ROOT'}
    need(len(outside_rows) == 90 and len(allowed_extras) == 50 and not set(outside_rows) & core
         and all(u in before and before[u]['primary_image'] is None for u in outside_rows), 'Outside90/qualified50 baseline envelope differs')
    cd, core_details = detail_baseline(cfg['core_detail_baseline'], CORE_DETAIL_SHA,
        'PASS_ACTUAL_PREPUBLICATION_CORE_DETAILS', core, before_by_locale, pins)
    need(same_ref(cd['core_scope'], c['core_scope']), 'Core detail/scope pin differs')
    od = ref(cfg['external_candidate_detail_baseline'], pins)
    external_scope = ref(od['candidate_scope'], pins)
    need(ids(external_scope['candidate_ids']) == set(outside_rows) and external_scope['baseline']['sha256'] == BASELINE_SHA,
         'Outside detail captured a different candidate set')
    _, outside_details = detail_baseline(cfg['external_candidate_detail_baseline'], OUTSIDE_DETAIL_SHA,
        'PASS_ACTUAL_PREPUBLICATION_EXTERNAL_CANDIDATE_DETAILS', set(outside_rows), before_by_locale, pins)
    before_details = {**core_details, **outside_details}
    plan = ref(cfg['positive_plan'], pins)
    need(plan['status'] == 'ROOT_POSITIVE_TARGETS_FROZEN' and plan['baseline']['sha256'] == BASELINE_SHA
         and plan['root_work_contract_sha256'] == CONTRACT_SHA, 'Final ROOT positive plan not frozen')
    need(ids(plan['core_UUIDs']) == core and ids(plan['protected_core_UUIDs']) == protected, 'Final core/protected plan differs')
    groups = unique_rows(plan['groups'], 'group_id', 'Final ROOT groups')
    need(groups and all(g['kind'] in KINDS for g in groups.values()), 'Final group kinds differ')
    targets = set()
    for g in groups.values():
        target_set = ids(g['target_ids']); need(not targets & target_set, 'Same target assigned to multiple assets'); targets |= target_set
    need(core_gaps <= targets and targets - core_gaps <= allowed_extras and not targets & protected
         and all(before[u]['primary_image'] is None for u in targets), 'Only160core gaps plus explicitly qualified/ROOT-adopted outside empties are eligible')
    need(ids(plan['positive_target_ids']) == targets and plan['new_binding_count'] == len(targets)
         and plan['core_count'] == 172 and plan['core_image_gaps_before'] == 160
         and plan['additional_confirmed_compatible_targets'] == len(targets - core_gaps), 'Final plan dynamic target arithmetic differs')
    need(plan['new_master_count'] == sum(g['kind'] == 'new_generation' for g in groups.values())
         and plan['reused_master_count'] == sum(g['kind'] == 'existing_registered_original' for g in groups.values()), 'Final group kind arithmetic differs')
    L = ref({'path': str(ledger_path), 'sha256': ledger_sha}, pins)
    need(L['status'] == FINAL_LEDGER_STATUS and L['baseline_sha256'] == BASELINE_SHA
         and L['root_work_contract_sha256'] == CONTRACT_SHA, 'Actual final frozen image ledger required')
    need(all(type(L[k]) is int and L[k] == 0 for k in ('items_changed', 'existing_images_replaced', 'new_card_creations',
                                                    'deletions', 'merges', 'deployments')), 'Image-only mutation boundary exceeded')
    assets = L['accepted_assets']; ops = L['media']
    need(set(assets) == set(groups) and set(ops) == targets
         and len({o['media_id'] for o in ops.values()}) == len(targets), 'Final assets/actual Owner operation union differs')
    accepted_shas = {a['sha256'] for a in assets.values()}
    need(len(accepted_shas) == len(assets), 'Distinct originals must not be separate asset groups')
    blocked = ref(cfg['blocked_native_shas'], pins); blocked_shas = blocked['blocked_sha256s']
    need(len(blocked_shas) == len(set(blocked_shas)) and all(isinstance(v,str) and SHA_RE.fullmatch(v) for v in blocked_shas)
         and not accepted_shas & set(blocked_shas), 'Blocked/native selection conflict')
    calls, produced = produced_calls(L, groups, pins)
    need(set(produced) - accepted_shas <= set(blocked_shas), 'Every unselected successful output requires explicit ROOT blacklist')
    blocked_rows = unique_rows(blocked['rows'], 'sha256', 'ROOT blocked outputs')
    need(set(blocked_rows) == set(blocked_shas), 'ROOT blacklist rows/SHA list differ')
    for digest, row in blocked_rows.items():
        decision_ok = row['decision'] == 'REJECTED_DO_NOT_PUBLISH'
        if digest == INCORRECT_260_SHA:
            decision_ok = (row['group_id'] == 'NEXT4-IK260-FOUR-FOLD'
                           and row['decision'] == 'SUPERSEDED_WITHIN_BATCH_REQUIRES_CORRECTIVE_PUBLICATION')
        need(row['ROOT_FULL_viewed'] is True and decision_ok
             and row['reasons'] and any(same_ref(row['receipt'], c['receipt_ref']) for c in produced.get(digest, [])),
             'Blocked output lacks actual produced receipt and ROOT FULL reason')
    standard_file = R / 'backend/src/scale_model_collection/catalogue_illustration_visual_standard.py'
    binary({'path': str(standard_file), 'sha256': STANDARD_SOURCE_SHA}, pins)
    sys.dont_write_bytecode = True
    standard = importlib.import_module('scale_model_collection.catalogue_illustration_visual_standard')
    need(Path(standard.__file__).resolve() == standard_file.resolve()
         and standard.VISUAL_STANDARD_CHECKSUM == STANDARD_SHA, 'Pinned canonical pure-raster inspection required')
    native_checks = []; lineage = []; kinds = {}; accepted_calls = set()
    for gid, asset in assets.items():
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
            final_root = final_scope_adoption(scope_ref, asset, root, target_set, pins)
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
        if tech['passenger_car_target'] != 'pass':
            need(isinstance(root.get('advisory_framing_exception'),str) and root['advisory_framing_exception'].strip(),
                 'Non-pass framing requires explicit honest ROOT advisory qualification')
        if kind == 'new_generation':
            need(a['technical'] == tech, 'Produced pure technical receipt differs from current native inspection')
        native_checks.append(dict(group_id=gid,kind=kind,sha256=digest,technical=tech,
            framing_advisory_result=tech['passenger_car_target'],ROOT_framing_qualification=root.get('advisory_framing_exception')))
        for uid in target_set:
            op = ops[uid]; need(str(UUID(op['media_id'])) == op['media_id'], 'Canonical new media UUID required')
            need(op['group_id'] == gid and op['item_id'] == uid
                 and op['original_sha256'] == op['actual_owner_original_sha256'] == digest
                 and op['actual_owner_original_sha_verified'] is True, 'Actual Owner/native binding differs')
            need(op['status'] == 'OWNER_UI_PUBLISHED_SHA_EXACT' and op['image_kind'] == 'illustration'
                 and op['granularity'] == 'base_vehicle' and op['actual_technical_codes_read'] is True
                 and op['card_fields_edited'] is False
                 and all(isinstance(op[k],str) and SHA_RE.fullmatch(op[k]) for k in ('selection_fingerprint','publication_fingerprint')),
                 'Actual Owner terminal codes/fingerprints required')
    correction = within_batch_corrections(cfg, L, before, targets, groups, pins)
    capture_provenance = owner_capture_provenance(L, correction, pins)
    owner_docs = [ref(value, pins) for value in cfg['owner_publication_receipts']]
    need(len(owner_docs) == len(targets) and {o['item_id'] for o in owner_docs} == targets
         and all(o == ops[o['item_id']] for o in owner_docs), 'Every durable actual Owner receipt must exactly equal frozen ledger operation')
    old_media = {r['primary_image']['media_id'] for r in before.values() if r['primary_image']}
    need(not old_media & {o['media_id'] for o in ops.values()}, 'New bindings must use new registered media IDs')
    for value in cfg['additional_input_pins']:
        binary(value, pins)
    hp = path(cfg['public_helper']['path']); binary(cfg['public_helper'], pins)
    spec = importlib.util.spec_from_file_location('next4_reviewed_anonymous_GET_helpers_only', hp)
    helper = importlib.util.module_from_spec(spec); spec.loader.exec_module(helper)
    need(helper.API == 'https://omaverstas.com/api/v1/catalogue', 'Reviewed public origin differs')
    stable(pins)
    return dict(cfg=cfg,L=L,b=b,c=c,plan=plan,groups=groups,assets=assets,ops=ops,targets=targets,core=core,
        core_gaps=core_gaps,protected=protected,before=before,before_details=before_details,kinds=kinds,
        native_checks=native_checks,lineage=lineage,call_count=len(calls),h=helper,pins=pins,
        within_batch_correction_checks=correction,owner_capture_provenance=capture_provenance,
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
    h=x['h']; receipts=[]; recoveries=[]; census={}; references={}; bodies=[]; protected_checks=[]; N=len(x['targets'])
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
        need(sum(bool(row['primary_image']) for row in rows) == 1498+N
             and all(current[uid]['primary_image'] for uid in x['core']), 'Final image count/core172 completion differs')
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
    # The 12 protected core cards also have real prepublication DETAIL snapshots: compare JSON,
    # without claiming a public-original download or rereading every old site's image body.
    def protected_detail(pair):
        uid, locale=pair; doc,rr=h.get_json('/items/'+uid,locale,None,recoveries); projected=h.projection(doc)
        need(projected == x['before_details'][(uid,locale)], 'Protected core before-detail projection changed: '+uid+' '+locale)
        return dict(item_id=uid,locale=locale,prepublication_detail_projection_exact=True),rr
    with ThreadPoolExecutor(max_workers=2) as pool:
        for row, rr in pool.map(protected_detail,[(uid,loc) for uid in sorted(x['protected']) for loc in ('ru','en')]):
            protected_checks.append(row); receipts.append(rr)
    need(len(bodies) == 2*N and len(protected_checks) == 24, 'Fresh target/protected detail coverage incomplete')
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
    return dict(schema='NEXT_FOUR_IMAGE_FINAL_PUBLIC_V1',status='PASS_PUBLIC_SCOPE',total_current_items=4045,
        core_card_count=172,core_final_image_count=172,core_final_image_gaps=[],new_primary_media_bindings=N,
        baseline_primary_media=1498,final_primary_media=1498+N,accepted_asset_groups=len(x['assets']),
        accepted_new_generation_groups=sum(v == 'new_generation' for v in x['kinds'].values()),
        accepted_existing_original_groups=sum(v == 'existing_registered_original' for v in x['kinds'].values()),
        actual_generation_call_count=x['call_count'],actual_successful_tool_payload_checks=x['successful_call_checks'],
        unobserved_failed_tool_schema_accepted=False,old1498_primary_bindings_exact_RU_EN=True,
        preexisting_baseline_primary_images_replaced=0,within_batch_corrective_UI_publications=16,
        unique_final_new_primary_targets=N,total_actual_media_UI_publications=N+16,
        within_batch_correction_checks=x['within_batch_correction_checks'],
        actual_Owner_capture_provenance=x['owner_capture_provenance'],
        mutation_scope_qualification='No preexisting1498 primary replaced; sixteen current-batch incorrect260 images explicitly superseded through ordinary Owner UI. Corrections do not add unique target cards or final primary count.',
        all_UUIDs_and_list_projection_fields_timestamps_preserved=True,
        all_target_and_protected_core_prepublication_detail_fields_aliases_timestamps_preserved=True,
        detail_aliases_pre_batch_preservation_claim=True,
        public_field_preservation_scope='ALL4045_BASELINE_RUEN_LIST_PROJECTION_FIELDS_TIMESTAMPS_AND_OLD1498_PRIMARIES;TARGETS_PLUS12_PROTECTED_CORE_RUEN_BEFORE_DETAIL_FIELDS_ALIASES_TIMESTAMPS',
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
