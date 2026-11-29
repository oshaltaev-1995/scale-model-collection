#!/usr/bin/env python3
"""NEXT2 image-only verifier draft. No HTTP on import; root enables sole gate after final pins.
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
BASELINE_SHA = '5c9818615d29aef736eaf72181e776415b3c8bbc39ec0fb598c09c10f5c2d9f8'
CONTRACT_SHA = 'e8c1bc06d16f2849b07084a68b1a7376639f707eff80e7dcd4f0337cbbcd39ed'
HELPER_SHA = 'd581d9f79cab8671f3f6b91e89f87e2dc718e2601c093bf8ee2daa18d2afa11b'
STANDARD_SHA = 'b171d79ba72e40b4f0a85ccccff3946feb7883127c4dd6e907f81d360b97edda'
STANDARD_SOURCE_SHA = 'e219b06dd364957a93bb0e1a30bcb6e3982359ea73d4c8688ed7230111bf0939'
DETAIL_ALIAS_DIAGNOSTIC_SHA = '07e6be32f8f3468021ceb7dfd5a8c7fd55f4c5c9403765e9e58df2a53fe7e407'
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
    key = next((k for k in ('completed_at_utc', 'at_utc', 'sealed_at_utc') if k in value), None)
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


def produced_calls(ledger, groups, pins):
    calls = []; grants = set(); produced = {}
    entries = ledger['generation_attempts']
    need(len(entries) == len({str(path(r['path'])) for r in entries}), 'Duplicate actual generation receipt')
    for entry in entries:
        a = ref(entry, pins); gid = a['group_id']
        need(gid in groups and groups[gid]['kind'] == 'new_generation', 'Produced call outside final generated group')
        need(a['tool'] == 'image_gen.imagegen' and a['call_count_this_receipt'] == 1 and a['foreign_conditioning_pixels'] == 0 and a['pixel_transforms'] == [] and a['byte_identical_copy'] is True and a['producer_FULL_viewed_actual_output'] is True, 'Actual one-call builtin/zero-foreign native receipt required')
        digest = a['sha256']; need(digest == a['original_sha256'], 'Produced original SHA differs')
        need(binary({'path': a['native_original_path'], 'sha256': digest}, pins) == binary({'path': a['workspace_master_path'], 'sha256': digest}, pins), 'Original/workspace native byte identity differs')
        args = ref({'path': a['arguments_path'], 'sha256': a['arguments_sha256']}, pins)
        need(set(args) <= {'prompt', 'referenced_image_paths', 'transparent_background'} and isinstance(args['prompt'], str) and args['prompt'] and args['transparent_background'] is False, 'Exact opaque tool arguments required')
        seal = ref({'path': a['precall_seal_path'], 'sha256': a['precall_seal_sha256']}, pins)
        authority = ref({'path': a['rootGO_ref'], 'sha256': a['rootGO_sha256']}, pins)
        need(authority['root_work_contract_sha256'] == CONTRACT_SHA and authority['foreign_conditioning_pixels'] == 0, 'ROOT generation authority contract differs')
        need(seal['group_id'] == gid and path(seal['arguments_path']) == path(a['arguments_path']) and seal['arguments_sha256'] == a['arguments_sha256'], 'Precall exact argument seal differs')
        need(path(seal['rootGO_ref']) == path(a['rootGO_ref']) and seal['rootGO_sha256'] == a['rootGO_sha256'] and seal['foreign_conditioning_pixels'] == 0, 'Precall ROOT authority differs')
        counts = [seal[k] for k in ('call_count_authorized_this_seal', 'call_count_authorized', 'authorized_calls', 'calls_authorized') if k in seal]
        need(counts and all(type(v) is int and v == 1 for v in counts), 'One actual call per precall seal')
        call_targets = ids(a['target_ids']); need(call_targets == ids(seal['target_ids']) and call_targets <= ids(groups[gid]['target_ids']), 'Initial/core generation scope differs from final group')
        matches = [(i, r) for i, r in enumerate(authority['rows']) if r['group_id'] == gid and path(r['arguments_path']) == path(a['arguments_path']) and r['arguments_sha256'] == a['arguments_sha256']]
        need(len(matches) == 1, 'Exact one ROOT GO row required'); index, row = matches[0]
        need(ids(row['target_ids']) == call_targets, 'ROOT GO call target tuple differs')
        initial = authority['status'] == 'ROOT_AUTHORIZED_BUILTIN_INITIAL_CALLS_ONLY'
        need(initial or authority['status'] == 'ROOT_AUTHORIZED_BUILTIN_CORRECTION_CALLS_ONLY', 'Unknown generation authority status')
        count = 'initial_calls_authorized' if initial else 'corrective_calls_authorized'
        need(type(row.get(count)) is int and row[count] == 1, 'ROOT grants exactly one call')
        grant = (str(path(a['rootGO_ref'])), a['rootGO_sha256'], index)
        need(grant not in grants, 'ROOT GO row consumed twice'); grants.add(grant)
        need(stamp(authority) <= stamp(seal) <= stamp(a), 'GO/precall/produced chronology differs')
        inputs = args.get('referenced_image_paths', [])
        need(isinstance(inputs, list), 'Explicit input list type')
        if initial:
            need(authority['conditioning_mode'] == 'FRESH_TEXT_ONLY' and not inputs, 'Initial call must be fresh text only, no conditioning pixels')
        else:
            need(len(inputs) == 1, 'Correction uses exactly one previous OWN native')
        call = {'receipt': a, 'receipt_ref': entry, 'arguments': args, 'inputs': inputs, 'initial': initial, 'seal_time': stamp(seal), 'completed_time': stamp(a), 'row': row}
        calls.append(call); produced.setdefault(digest, []).append(call)
    for call in calls:
        if call['initial']:
            continue
        digest = sha(path(call['inputs'][0]).read_bytes())
        need(any(v['receipt']['group_id'] == call['receipt']['group_id'] and v['completed_time'] < call['seal_time'] for v in produced.get(digest, [])), 'Correction input must be earlier same-group OWN native')
        need(call['row']['own_edit_target_sha256'] == digest, 'ROOT exact own edit input SHA differs')
        binary({'path': call['inputs'][0], 'sha256': digest}, pins)
    return calls, produced


def local_inputs(binding_path, binding_sha, ledger_path, ledger_sha):
    """Pure-local final actual inputs. No GET and no mutation; no fabricated fixtures."""
    pins = {str(Path(__file__).resolve()): sha(Path(__file__).read_bytes())}
    cfg = ref({'path': str(binding_path), 'sha256': binding_sha}, pins)
    need(cfg['ready_for_final_http'] is True and cfg['verification_code_sha256'] == pins[str(Path(__file__).resolve())], 'Final external code/input binding required')
    need(cfg['baseline']['sha256'] == BASELINE_SHA and cfg['root_work_contract']['sha256'] == CONTRACT_SHA and cfg['public_helper']['sha256'] == HELPER_SHA, 'Reviewed helper/baseline/authority pin differs')
    b = ref(cfg['baseline'], pins); c = ref(cfg['root_work_contract'], pins)
    need(b['status'] == 'PASS_PUBLIC_BASELINE' and b['total_items'] == 4045 and b['primary_media_count'] == 1491 and b['predecessor_items_fields_media_exact_RU_EN'] is True, 'Actual starting public baseline required')
    before = {r['id']: r for r in b['global_public_census']['items']}
    need(len(before) == len(b['global_public_census']['items']) == len(b['global_public_census']['items_ru']) == 4045 and set(before) == {r['id'] for r in b['global_public_census']['items_ru']}, 'Baseline UUID/locale coverage')
    need(sum(bool(r['primary_image']) for r in before.values()) == 1491, 'Baseline original primaries arithmetic')
    core = ids(c['core_UUIDs']); core_gaps = ids(c['positive_core_targets']); protected = ids(c['protected_core_existing_UUIDs'])
    need(len(core) == c['core_count'] == 7 and len(core_gaps) == c['core_unillustrated_count'] == 6 and core_gaps | protected == core and not core_gaps & protected, 'Root core7/coregap6/protected1 contract differs')
    need(all(before[u]['primary_image'] is None for u in core_gaps) and all(before[u]['primary_image'] for u in protected), 'Core initial media state differs')
    plan = ref(cfg['positive_plan'], pins)
    need(plan['status'] == 'ROOT_POSITIVE_TARGETS_FROZEN' and plan['baseline']['sha256'] == BASELINE_SHA and plan['root_work_contract_sha256'] == CONTRACT_SHA, 'Final positive image scope not frozen or wrong authority')
    need(ids(plan['core_UUIDs']) == core and ids(plan['protected_core_UUIDs']) == protected, 'Final plan core/protected declarations differ')
    groups = {g['group_id']: g for g in plan['groups']}
    need(groups and len(groups) == len(plan['groups']) and all(g['kind'] in KINDS for g in groups.values()), 'Distinct final group kinds required')
    targets = set()
    for g in groups.values():
        scope = ids(g['target_ids']); need(not targets & scope, 'Target appears in multiple final groups'); targets |= scope
    need(core_gaps <= targets and not protected & targets and all(u in before and before[u]['primary_image'] is None for u in targets), 'Only root-approved baseline-empty targets may change')
    need(ids(plan['positive_target_ids']) == targets and plan['new_binding_count'] == len(targets), 'Final positive target union/count differs')
    need(plan['new_master_count'] == sum(g['kind'] == 'new_generation' for g in groups.values()) and plan['reused_master_count'] == sum(g['kind'] == 'existing_registered_original' for g in groups.values()), 'Final group kind arithmetic differs')
    need(plan['core_count'] == len(core) and plan['core_image_gaps_before'] == len(core_gaps) and plan['additional_confirmed_compatible_targets'] == len(targets - core_gaps), 'Final core/extra arithmetic differs')
    # List deliberately omits stored aliases; detail returns them. Pin current observed values,
    # never infer pre-batch detail aliases from the older list-only baseline.
    need(cfg['detail_alias_diagnostic']['sha256'] == DETAIL_ALIAS_DIAGNOSTIC_SHA, 'Reviewed exact alias-projection diagnostic required')
    alias_diag = ref(cfg['detail_alias_diagnostic'], pins)
    need(alias_diag['status'] == 'ACTUAL_ANONYMOUS_DETAIL_GALLERY_DIAGNOSTIC' and alias_diag['production_mutations'] is False, 'Actual read-only alias diagnostic required')
    detail_aliases = {}
    for row in alias_diag['rows']:
        uid, locale = row['item_id'], row['locale']; key = (uid, locale)
        need(uid in targets and locale in ('ru', 'en') and key not in detail_aliases and row['detail_dimensions'] == [1536,1024], 'Alias diagnostic target/locale coverage differs')
        difference = row['differences']; need(set(difference) <= {'aliases'}, 'Other detail/gallery differences cannot be normalized')
        observed = before[uid]['aliases']
        if difference:
            value = difference['aliases']
            need(set(value) == {'gallery','detail'} and value['gallery'] == before[uid]['aliases'], 'Diagnostic list alias differs from preserved baseline')
            observed = value['detail']
        need(isinstance(observed, list) and all(isinstance(v, str) for v in observed) and observed == sorted(set(observed)), 'Exact sorted current detail aliases required')
        need(len(row['receipts']) == 2 and all(v['status'] == 200 and v['authenticated'] is False and v['content_type'] == 'application/json' for v in row['receipts']), 'Actual anonymous JSON diagnostic receipts required')
        detail_aliases[key] = observed
    need(set(detail_aliases) == {(u,l) for u in targets for l in ('ru','en')}, 'Exact per-target RUEN alias diagnostic required')
    L = ref({'path': str(ledger_path), 'sha256': ledger_sha}, pins)
    need(L['status'] == FINAL_LEDGER_STATUS and L['baseline_sha256'] == BASELINE_SHA and L['root_work_contract_sha256'] == CONTRACT_SHA, 'Actual frozen final ledger required')
    need(all(type(L[k]) is int and L[k] == 0 for k in ('items_changed', 'existing_images_replaced', 'new_card_creations', 'deletions', 'merges', 'deployments')), 'Image-only boundary exceeded')
    assets = L['accepted_assets']; ops = L['media']
    need(set(assets) == set(groups) and set(ops) == targets and len({o['media_id'] for o in ops.values()}) == len(targets), 'Final assets/Owner union differs')
    need(len({a['sha256'] for a in assets.values()}) == len(assets), 'Distinct group originals required; merge identical approved scopes explicitly')
    blocked = ref(cfg['blocked_native_shas'], pins); need(not {a['sha256'] for a in assets.values()} & set(blocked['blocked_sha256s']), 'Blocked output selected')
    calls, produced = produced_calls(L, groups, pins)
    standard_file = R / 'backend/src/scale_model_collection/catalogue_illustration_visual_standard.py'
    binary({'path': str(standard_file), 'sha256': STANDARD_SOURCE_SHA}, pins)
    sys.dont_write_bytecode = True
    standard = importlib.import_module('scale_model_collection.catalogue_illustration_visual_standard')
    need(Path(standard.__file__).resolve() == standard_file.resolve() and standard.VISUAL_STANDARD_CHECKSUM == STANDARD_SHA, 'Exact canonical inspection module required')
    native_checks = []; lineage = []; kinds = {}
    for gid, asset in assets.items():
        g = groups[gid]; kind = g['kind']; kinds[gid] = kind; scope = ids(g['target_ids']); digest = asset['sha256']
        need(asset['group_id'] == gid and asset['asset_kind'] == kind and ids(asset['target_ids']) == scope, 'Final accepted asset/group tuple differs')
        binary({'path': asset['native_path'], 'sha256': digest}, pins)
        root = adoption(asset['root_adoption'], asset, kind, scope, pins)
        adoption(g.get('scope_adoption', asset['root_adoption']), asset, kind, scope, pins, exact=True)
        if kind == 'new_generation':
            matches = [v for v in produced.get(digest, []) if same_ref(v['receipt_ref'], asset['produced_receipt'])]
            need(len(matches) == 1, 'Accepted generated asset requires exact produced receipt'); a = matches[0]['receipt']
            need(a['group_id'] == gid and ids(a['target_ids']) <= scope and a['arguments_sha256'] == asset['arguments_sha256'] and path(a['arguments_path']) == path(asset['arguments_path']) and path(a['workspace_master_path']) == path(asset['native_path']) and path(a['native_original_path']) == path(asset['native_original_path']), 'Generated accepted tuple differs')
            need(root['arguments_sha256'] == asset['arguments_sha256'] and path(root['arguments_path']) == path(asset['arguments_path']) and same_ref(root['produced_receipt'], asset['produced_receipt']) and path(root['native_original_path']) == path(asset['native_original_path']), 'Initial ROOT generated adoption lacks exact produced tuple')
        else:
            need(root['source_public_item_id'] == asset['source_public_item_id'] and root['source_public_media_id'] == asset['source_public_media_id'] and root['source_proof'] == asset['source_proof'], 'ROOT reuse literal provenance differs')
            lineage.append({'group_id': gid, **reuse_lineage(asset, before, pins)})
        with Image.open(path(asset['native_path'])) as im:
            im.load(); need(im.format == 'PNG' and im.size == (1536, 1024) and im.convert('RGBA').getchannel('A').getextrema() == (255, 255) and not im.getexif() and not any(k.lower() in {'exif', 'xmp', 'xml:com.adobe.xmp'} for k in im.info), 'Registered native PNG/opacity/metadata gate')
        tech = standard.inspect_visual_standard_raster(path(asset['native_path'])).model_dump(mode='json')
        need(tech['exact_canvas'] and tech['opaque_canvas'] and tech['background_compliant'] and tech['clipping'] != 'fail', 'Canonical technical gate; advisory framing is root-qualified')
        native_checks.append({'group_id': gid, 'kind': kind, 'sha256': digest, 'technical': tech})
        for uid in scope:
            op = ops[uid]; need(str(UUID(op['media_id'])) == op['media_id'], 'Canonical new media UUID')
            need(op['group_id'] == gid and op['item_id'] == uid and op['original_sha256'] == op['actual_owner_original_sha256'] == digest and op['actual_owner_original_sha_verified'] is True, 'Actual Owner/native binding tuple differs')
            need(op['status'] == 'OWNER_UI_PUBLISHED_SHA_EXACT' and op['image_kind'] == 'illustration' and op['granularity'] == 'base_vehicle' and op['actual_technical_codes_read'] is True and op['card_fields_edited'] is False and all(SHA_RE.fullmatch(op[k]) for k in ('selection_fingerprint', 'publication_fingerprint')), 'Actual Owner terminal codes/fingerprints required')
    owner_docs = [ref(v, pins) for v in cfg['owner_publication_receipts']]
    need(len(owner_docs) == len(targets) and len({o['item_id'] for o in owner_docs}) == len(targets) and {o['item_id'] for o in owner_docs} == targets and all(o == ops[o['item_id']] for o in owner_docs), 'Durable actual Owner receipts must equal every final operation')
    old_media = {v['primary_image']['media_id'] for v in before.values() if v['primary_image']}
    need(not {o['media_id'] for o in ops.values()} & old_media, 'New targets require new actual registered media IDs')
    for value in cfg['additional_input_pins']:
        binary(value, pins)
    hp = path(cfg['public_helper']['path']); binary(cfg['public_helper'], pins)
    spec = importlib.util.spec_from_file_location('next2_reviewed_public_get_helpers_only', hp)
    helper = importlib.util.module_from_spec(spec); spec.loader.exec_module(helper)
    stable(pins)
    return dict(cfg=cfg, L=L, b=b, c=c, plan=plan, groups=groups, assets=assets, ops=ops, targets=targets, core=core, core_gaps=core_gaps, before=before, kinds=kinds, native_checks=native_checks, lineage=lineage, detail_alias_expectations=detail_aliases, call_count=len(calls), h=helper, pins=pins)


def public_body(helper, url, label, locale, dimensions, recoveries):
    raw, receipt = helper.fetch(url, label, locale, recoveries)
    need(receipt['content_type'] == 'image/webp', 'Public derivative MIME differs')
    with Image.open(BytesIO(raw)) as im:
        im.load(); need(im.format == 'WEBP' and list(im.size) == dimensions and im.convert('RGBA').getchannel('A').getextrema() == (255, 255), 'Public WebP decode gate')
        need(not im.getexif() and not any(k.lower() in {'exif', 'xmp', 'xml:com.adobe.xmp'} for k in im.info), 'Public image metadata refused')
        rgb = im.convert('RGB'); need(max(ImageStat.Stat(rgb).var) > 25, 'Blank/flat placeholder derivative refused')
        receipt.update(decoded_format=im.format, dimensions=list(im.size), opaque=True, no_exif=True, no_xmp=True, decoded_pixel_sha256=sha(rgb.tobytes()))
    return receipt


def verify(x):
    h = x['h']; receipts = []; recoveries = []; census = {}; references = {}; body_checks = []; N = len(x['targets'])
    for locale, key in [('ru', 'items_ru'), ('en', 'items')]:
        raw, rr = h.paged('/items', locale, recoveries); receipts += rr
        rows = sorted(map(h.projection, raw), key=lambda r: r['id']); current = {r['id']: r for r in rows}; before = {r['id']: r for r in x['b']['global_public_census'][key]}
        need(len(rows) == len(current) == 4045 and set(current) == set(before), 'Global public UUID set changed')
        for uid, old in before.items():
            after = current[uid]
            if uid not in x['targets']:
                need(after == old, 'Old/out-of-scope public fields, timestamps or primary changed: ' + uid)
            else:
                need({k:v for k,v in after.items() if k != 'primary_image'} == {k:v for k,v in old.items() if k != 'primary_image'}, 'Target stable public fields/timestamps changed: ' + uid)
                im = after['primary_image']; need(im and im['media_id'] == x['ops'][uid]['media_id'] and im['media_type'] == 'image/webp' and [im['width'],im['height']] == [960,640] and im['content_kind'] == 'prototype_illustration' and im['prototype_granularity'] == 'base_vehicle', 'Target actual gallery metadata differs')
        need(sum(bool(r['primary_image']) for r in rows) == 1491 + N and all(current[u]['primary_image'] for u in x['core']), 'Final primary count/core7 completion differs')
        census[key] = rows
        print(json.dumps({'phase':'CENSUS_LOCALE_VERIFIED','locale':locale,'items':4045,'new_bindings':N}), flush=True)
    for locale in ['ru','en']:
        for endpoint in ['brands','scales','series','manufacturers']:
            raw, rr = h.paged('/' + endpoint, locale, recoveries); receipts += rr
            current = {v['id']:v for v in raw}; old = {v['id']:v for v in x['b']['public_references'][endpoint+'_'+locale]}
            need(set(current) == set(old) and all({k:current[uid][k] for k in row} == row for uid,row in old.items()), 'Public reference fields/counts changed')
            references[endpoint+'_'+locale] = [{k:v for k,v in row.items() if k != 'logo_url'} for row in raw]
    def target(pair):
        uid, locale = pair; listed = next(v for v in census['items_ru' if locale=='ru' else 'items'] if v['id']==uid)
        gallery, r1 = h.get_json('/items', locale, {'manufacturer_id':listed['manufacturer_id'],'q':listed['name'],'page':1,'page_size':100}, recoveries)
        found = [v for v in gallery['items'] if v['id']==uid]; need(len(found)==1 and h.projection(found[0])==listed, 'Fresh gallery JSON differs')
        gb = public_body(h, found[0]['primary_image']['url'], 'Gallery '+uid, locale, [960,640], recoveries)
        detail, r2 = h.get_json('/items/'+uid, locale, None, recoveries); p = h.projection(detail)
        need(p['primary_image'] and [p['primary_image']['width'],p['primary_image']['height']]==[1536,1024], 'Detail metadata dimensions differ')
        observed_detail_aliases = p['aliases']
        need(observed_detail_aliases == x['detail_alias_expectations'][(uid,locale)], 'Fresh detail aliases differ from pinned actual diagnostic: '+uid+' '+locale)
        p['aliases'] = listed['aliases']  # Only after exact current detail-alias value is checked.
        p['primary_image']['width']=960; p['primary_image']['height']=640; need(p==listed, 'Fresh detail/gallery non-alias fields or exactmedia differ: '+uid+' '+locale)
        db = public_body(h, detail['primary_image']['url'], 'Detail '+uid, locale, [1536,1024], recoveries)
        return {'item_id':uid,'group_id':x['ops'][uid]['group_id'],'locale':locale,'media_id':x['ops'][uid]['media_id'],'gallery':gb,'detail':db,'list_aliases_observed':listed['aliases'],'detail_aliases_observed':observed_detail_aliases,'alias_projection_difference_recorded':observed_detail_aliases != listed['aliases']}, [r1,r2]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for row, rr in pool.map(target, [(u,l) for u in sorted(x['targets']) for l in ['ru','en']]):
            body_checks.append(row); receipts += rr
    need(len(body_checks)==2*N, 'Fresh body coverage incomplete')
    for uid in x['targets']:
        pair=[v for v in body_checks if v['item_id']==uid]
        need(len(pair)==2 and all(pair[0][role]['sha256']==pair[1][role]['sha256'] and pair[0][role]['decoded_pixel_sha256']==pair[1][role]['decoded_pixel_sha256'] for role in ['gallery','detail']), 'RU/EN derivative identity differs')
    for role in ['gallery','detail']:
        by_group={gid:{v[role]['decoded_pixel_sha256'] for v in body_checks if v['group_id']==gid} for gid in x['groups']}
        need(all(len(hashes)==1 for hashes in by_group.values()), 'Compatible targets must share same decoded derivative pixels per role')
        need(len({next(iter(v)) for v in by_group.values()})==len(by_group), 'Different asset groups share placeholder/duplicate decoded body')
    stable(x['pins'])
    return {'schema':'NEXT_TWO_IMAGE_FINAL_PUBLIC_V1','status':'PASS_PUBLIC_SCOPE','total_current_items':4045,'core_card_count':7,'core_final_image_count':7,'core_final_image_gaps':[],
        'new_primary_media_bindings':N,'baseline_primary_media':1491,'final_primary_media':1491+N,'accepted_asset_groups':len(x['assets']),
        'accepted_new_generation_groups':sum(v=='new_generation' for v in x['kinds'].values()),'accepted_existing_original_groups':sum(v=='existing_registered_original' for v in x['kinds'].values()),
        'actual_generation_call_count':x['call_count'],'old1491_primary_bindings_exact_RU_EN':True,'all_UUIDs_and_list_projection_fields_timestamps_preserved':True,
        'detail_alias_projection_diagnostic_sha256':DETAIL_ALIAS_DIAGNOSTIC_SHA,'fresh_detail_aliases_match_pinned_current_observation':True,'detail_aliases_pre_batch_preservation_claim':False,
        'public_field_preservation_scope':'ALL_BASELINE_RUEN_LIST_PROJECTION_FIELDS_AND_TIMESTAMPS;FRESH_DETAIL_EQUIVALENT_EXCEPT_EXACT_PINNED_CURRENT_DETAIL_ALIAS_PROJECTION',
        'shared_asset_decoded_body_identity_checked':True,'distinct_groups_decoded_body_uniqueness_checked':True,'native_checks':x['native_checks'],'existing_original_lineage_checks':x['lineage'],
        'new_binding_targets':sorted(x['targets']),'extra_cross_targets':sorted(x['targets']-x['core_gaps']),'global_public_census':census,'public_references':references,
        'detail_and_gallery_body_checks':body_checks,'request_receipts':receipts,'transport_recoveries':recoveries,'JSON_GET_count':len(receipts),'decoded_WebP_body_GET_count':2*len(body_checks),'total_successful_GET_count':len(receipts)+2*len(body_checks),
        'original_byte_identity_scope':'LOCAL_CURRENT_ORIGINAL_AND_ACTUAL_OWNER_SHA_NOT_PUBLIC_ORIGINAL_DOWNLOAD','auth_or_cookies_used':False,'signed_urls_persisted':False,'production_mutations':False,'atomic_database_snapshot_claim':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ['binding','ledger']:
        p.add_argument('--'+key,type=Path,required=True);p.add_argument('--'+key+'-sha',required=True)
    p.add_argument('--local-only',action='store_true');p.add_argument('--output',type=Path);a=p.parse_args()
    need(a.local_only or FINAL_INPUTS_BOUND, 'HTTP gate remains False')
    x=local_inputs(a.binding,a.binding_sha,a.ledger,a.ledger_sha)
    if a.local_only:
        print(json.dumps({'status':'PASS_LOCAL_ACTUAL_INPUTS_ONLY','HTTP_requests':0,'targets':len(x['targets']),'groups':len(x['assets']),'calls':x['call_count']}));return
    need(a.output is not None and not a.output.exists() and a.output.resolve().is_relative_to(W), 'Exclusive work output required')
    started=now();out=verify(x);out.update(started_at_utc=started,completed_at_utc=now(),baseline_sha256=BASELINE_SHA,binding_sha256=a.binding_sha,frozen_ledger_sha256=a.ledger_sha,verification_code_sha256=x['pins'][str(Path(__file__).resolve())],input_pins=x['pins']);stable(x['pins'])
    with a.output.open('xb') as file:
        file.write((json.dumps(out,ensure_ascii=False,indent=2)+'\n').encode())
    print(json.dumps({k:out[k] for k in ['status','new_primary_media_bindings','accepted_asset_groups','actual_generation_call_count','final_primary_media']}))


if __name__=='__main__':
    try:
        main()
    except (RuntimeError,KeyError,ValueError,TypeError,OSError,StopIteration) as error:
        raise SystemExit('VERIFICATION_REFUSED: '+str(error)) from None
