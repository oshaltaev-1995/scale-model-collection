#!/usr/bin/env python3
"""NEXT4 bounded documentary builder DRAFT. ROOT alone reviews/enables/runs after NET PASS.

No runtime imports, HTTP, subprocess, image reads or automatic reference chasing.
Writes an exclusive own staging tree, never the repository docs destination directly.
Documentary labels are not executable paths; this packet is not one-command replay.
"""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile

ROOT_BUILD_AUTHORIZED = True
OWN = Path(__file__).resolve().parent
W = next(p for p in Path(__file__).resolve().parents if (p / 'root-work-contract.json').is_file())
R = W.parents[1]
EVIDENCE = Path('docs/renovation-2026/evidence/AGAT-FINOKO-CLASSICBUS-SOVA-IMAGES-20261129')
BASELINE_SHA = '640fa5afee435774927ec5a8dc4c08df89fd804379dd8baf92a24e449c78f7f3'
CONTRACT_SHA = 'af9eac885717a6e73c76ca49bd5a9b34674c3cb1f25bb74867580c51e65c21cb'
CORE_SHA = '775bd5f5b191b83e53da8ff660efbf3d6f2395877668cee699f7cc9370d30edf'
PLAN_SHA = 'ed77f6ae25f6b669cbe930af9131b9461adac0724b4b2719d19333a432de4bbc'
STANDARD_SOURCE_SHA = 'e219b06dd364957a93bb0e1a30bcb6e3982359ea73d4c8688ed7230111bf0939'
SHA = re.compile(r'[0-9a-f]{64}')
PRIVATE_HOME = re.compile(r'/(?:Users|home)/[A-Za-z0-9._-]+/')
EMAIL = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b')
SIGNED_URL = re.compile(r'https?://[^\s"<>]*[?&](?:x-amz-[^=&#]+|x-goog-[^=&#]+|signature|sig|access_token|refresh_token|token|session|sid|credential|se|sp|sv)=[^\s"<>]*', re.I)
AUTH = re.compile(r'\bBearer\s+[A-Za-z0-9._~+/=-]{12,}|\b(?:sk-proj-|sk_live_)[A-Za-z0-9_-]{12,}')
EMBEDDED = re.compile(r'data:(?:image|audio|video|application)/[^\s;,]+;base64,[A-Za-z0-9+/=]{32,}', re.I)
HTML = re.compile(r'<!doctype\s+html|<html(?:\s|>)|<body(?:\s|>)|<script(?:\s|>)', re.I)
SECRET_KEYS = {'authorization', 'cookie', 'set-cookie', 'password', 'secret', 'api_key', 'access_token', 'refresh_token', 'csrf_token', 'credentials'}
RAW_KEYS = {'raw_html', 'source_html', 'html', 'raw_payload', 'log_payload', 'raw_record', 'raw_line', 'tool_output'}


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8')


def resolve(value):
    p = Path(value)
    return (p if p.is_absolute() else W / p).resolve()


def label(value):
    p = resolve(value)
    if p.is_relative_to(W):
        return 'WORK_NEXT4/' + p.relative_to(W).as_posix()
    if p.is_relative_to(R):
        return 'REPO/' + p.relative_to(R).as_posix()
    generated = Path.home() / '.codex/generated_images'
    if p.is_relative_to(generated):
        return 'GENERATED_IMAGES/' + p.relative_to(generated).as_posix()
    if p.is_relative_to(Path.home()):
        return 'USER_HOME/' + p.relative_to(Path.home()).as_posix()
    return 'EXTERNAL_FILE/' + sha(str(p).encode())[:16] + '/' + p.name


def clean_text(text):
    for prefix, token in [(str(W) + '/', 'WORK_NEXT4/'), (str(R) + '/', 'REPO/'),
                          (str(Path.home() / '.codex/generated_images') + '/', 'GENERATED_IMAGES/'),
                          (str(Path.home()) + '/', 'USER_HOME/')]:
        text = text.replace(prefix, token)
    text = SIGNED_URL.sub(lambda m: 'SIGNED_URL_OMITTED_SHA256_' + sha(m.group().encode()), text)
    text = EMAIL.sub(lambda m: 'EMAIL_OMITTED_SHA256_' + sha(m.group().encode()), text)
    text = EMBEDDED.sub(lambda m: 'EMBEDDED_DATA_OMITTED_SHA256_' + sha(m.group().encode()), text)
    return text


def clean(value, key=None):
    # These literal semantic strings never undergo a path substitution. Unsafe ones refuse at privacy gate.
    if key in {'prompt', 'literal_fields'} or (isinstance(key, str) and 'pointer' in key.lower()):
        return value
    if isinstance(value, dict):
        result = {}
        for k, v in value.items():
            nk = clean_text(k)
            need(nk not in result, 'Documentary key collision')
            if k.lower() in SECRET_KEYS and v not in (None, False, '', [], {}):
                raise RuntimeError('Credential-valued field refused: ' + k)
            if k.lower() in RAW_KEYS and v not in (None, False, '', [], {}):
                result[nk] = {'raw_content_omitted': True, 'original_value_sha256': sha(encoded(v))}
            else:
                result[nk] = clean(v, k)
        return result
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, str):
        if value.startswith('/') and (value.startswith(str(Path.home()) + '/') or value.startswith(str(R) + '/')):
            return label(value)
        return clean_text(value)
    return value


def privacy(raw, code=False):
    text = raw.decode('utf-8')
    need(not raw.startswith(b'\xef\xbb\xbf') and b'\x00' not in raw and b'\r' not in raw, 'UTF8 LF text required')
    need(not PRIVATE_HOME.search(text), 'Private home prefix survived scrubbing')
    need(not EMAIL.search(text) and not SIGNED_URL.search(text) and not AUTH.search(text), 'Sensitive value survived scrubbing')
    need(not EMBEDDED.search(text), 'Embedded binary payload refused')
    if not code:
        need(not HTML.search(text), 'Raw HTML refused')


class Reader:
    def __init__(self):
        self.pins = {}
        self.docs = {}

    def raw(self, value, digest, code=False):
        p = resolve(value)
        need(SHA.fullmatch(digest or '') is not None, 'Explicit original SHA required')
        need(p.suffix == ('.py' if code else '.json'), 'Only explicitly selected JSON/Python text inputs may be read')
        raw = p.read_bytes()
        need(len(raw) <= 128 * 1024 * 1024 and sha(raw) == digest, 'Pinned original differs: ' + p.name)
        need(str(p) not in self.pins or self.pins[str(p)] == digest, 'Conflicting input pin')
        self.pins[str(p)] = digest
        return raw

    def doc(self, reference):
        p = resolve(reference['path']); key = (str(p), reference['sha256'])
        if key not in self.docs:
            self.docs[key] = json.loads(self.raw(p, reference['sha256']))
        return self.docs[key]

    def stable(self):
        for p, digest in self.pins.items():
            need(sha(Path(p).read_bytes()) == digest, 'Input changed before/during staging: ' + Path(p).name)


def canonical_ids(values, count=None):
    need(isinstance(values, list) and len(values) == len(set(values)), 'Unique literal target list required')
    need(count is None or len(values) == count, 'Target count differs')
    return set(values)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('verification', 'code', 'binding'):
        parser.add_argument('--' + name, type=Path, required=True)
        parser.add_argument('--' + name + '-sha', required=True)
    parser.add_argument('--ledger', '--frozen-ledger', dest='ledger', type=Path, default=W / 'production-mutation-ledger-final-frozen-v2.json')
    parser.add_argument('--ledger-sha', '--frozen-ledger-sha', dest='ledger_sha', required=True)
    parser.add_argument('--output', type=Path, default=OWN / 'curated-staging-after-NET')
    args = parser.parse_args()
    need(ROOT_BUILD_AUTHORIZED, 'DRAFT gate False: ROOT must review/enable a separately pinned builder copy')
    output = args.output.resolve()
    need(output.is_relative_to(OWN) and not output.exists(), 'Exclusive own staging output required; direct docs writes refused')
    rd = Reader()
    vr = {'path':str(args.verification.resolve()), 'sha256':args.verification_sha}
    cr = {'path':str(args.code.resolve()), 'sha256':args.code_sha}
    br = {'path':str(args.binding.resolve()), 'sha256':args.binding_sha}
    lr = {'path':str(args.ledger.resolve()), 'sha256':args.ledger_sha}
    net = rd.doc(vr); cfg = rd.doc(br); ledger = rd.doc(lr)
    runtime = rd.raw(cr['path'], cr['sha256'], code=True)
    need(net['status'] == 'PASS_PUBLIC_SCOPE', 'Actual final NET PASS required')
    need(net['binding_sha256'] == br['sha256'] and net['frozen_ledger_sha256'] == lr['sha256']
         and net['verification_code_sha256'] == cr['sha256'] and cfg['verification_code_sha256'] == cr['sha256'],
         'NET/code/binding/frozen tuple differs')
    need(net['baseline_sha256'] == cfg['baseline']['sha256'] == BASELINE_SHA, 'Preceding NEXT2 baseline differs')
    need(cfg['root_work_contract']['sha256'] == CONTRACT_SHA and cfg['positive_plan']['sha256'] == PLAN_SHA,
         'Exact frozen contract/final plan required')
    contract = rd.doc(cfg['root_work_contract']); plan = rd.doc(cfg['positive_plan'])
    need(contract['core_scope']['sha256'] == CORE_SHA, 'Pinned root core scope differs')
    core = rd.doc(contract['core_scope']); baseline = rd.doc(cfg['baseline'])
    targets = canonical_ids(net['new_binding_targets'], 210); protected = canonical_ids(core['protected_core_ids'], 12)
    core_all = canonical_ids(core['core_ids'], 172); core_gaps = canonical_ids(core['core_gap_ids'], 160)
    need(not targets & protected and core_gaps <= targets and core_all == core_gaps | protected,
         'Core172/gaps160/protected12 scope differs')
    need(canonical_ids(plan['positive_target_ids'], 210) == targets and set(ledger['media']) == targets,
         'Final plan/actual Owner target union differs')
    need(plan['status'] == 'ROOT_POSITIVE_TARGETS_FROZEN' and plan['new_master_count'] == 54
         and plan['reused_master_count'] == 0 and plan['additional_confirmed_compatible_targets'] == 50,
         'Exact 54 generated assets and 50 qualified outside targets required')
    assets = ledger['accepted_assets']; attempts = ledger['generation_attempts']
    need(ledger['status']=='ALL_ACCEPTED_ASSETS_PUBLISHED_PENDING_FINAL_VERIFICATION' and ledger['root_work_contract_sha256']==CONTRACT_SHA,
         'Exact final frozen image ledger status/contract required')
    need(len(assets) == 54 and len(attempts) == 115 and ledger['within_batch_replacements_count'] == 16,
         'Final54/115/16 ledger tuple differs')
    need(all(ledger[k] == 0 for k in ('items_changed','existing_images_replaced','new_card_creations','deletions','merges','deployments')),
         'Image-only boundary exceeded')
    expected = {'total_current_items':4045,'core_card_count':172,'core_final_image_count':172,
                'new_primary_media_bindings':210,'baseline_primary_media':1498,'final_primary_media':1708,
                'accepted_asset_groups':54,'accepted_new_generation_groups':54,'accepted_existing_original_groups':0,
                'actual_generation_call_count':115,'within_batch_corrective_UI_publications':16,
                'unique_final_new_primary_targets':210,'total_actual_media_UI_publications':226}
    need(all(net[k] == v for k,v in expected.items()) and net['core_final_image_gaps'] == [], 'Actual NET54/210/115/1708/16 counts differ')
    for k in ('old1498_primary_bindings_exact_RU_EN','all_UUIDs_and_list_projection_fields_timestamps_preserved',
              'all_target_and_protected_core_prepublication_detail_fields_aliases_timestamps_preserved',
              'detail_aliases_pre_batch_preservation_claim','shared_asset_decoded_body_identity_checked',
              'distinct_groups_decoded_body_uniqueness_checked'):
        need(net[k] is True, 'Actual preservation/body gate required: ' + k)
    need(net['auth_or_cookies_used'] is False and net['signed_urls_persisted'] is False and net['production_mutations'] is False,
         'Anonymous readonly NET boundary differs')
    for ref in (vr, cr, br, lr):
        if ref is not vr:
            need(net['input_pins'].get(str(resolve(ref['path']))) == ref['sha256'], 'NET omitted exact external input tuple')

    # Explicit allowlist of text documents; never recurse references into images/HTML/census/logs.
    calls = []; go_docs = {}; go_ids = {}; grant_ids = set(); seal_paths = set(); initials = Counter(); native_by_path = {}
    for reference in attempts:
        receipt = rd.doc(reference)
        need(receipt['tool'] == 'image_gen.imagegen' and receipt['call_count_this_receipt'] == 1
             and receipt['status'] == 'GENERATED_PENDING_ROOT_AND_INDEPENDENT_QA', 'Unreviewed actual call schema')
        ar = {'path':receipt['arguments_path'],'sha256':receipt['arguments_sha256']}
        sr = {'path':receipt['precall_seal_path'],'sha256':receipt['precall_seal_sha256']}
        gr = {'path':receipt['rootGO_ref'],'sha256':receipt['rootGO_sha256']}
        arguments = rd.doc(ar); seal = rd.doc(sr); authority = rd.doc(gr)
        own = arguments.get('referenced_image_paths', [])
        need(set(arguments) <= {'prompt','transparent_background','referenced_image_paths'}
             and arguments['transparent_background'] is False and isinstance(arguments['prompt'],str)
             and len(own) in (0,1), 'Exact opaque one-own-or-zero-image tool args required')
        initials[receipt['group_id']] += not own
        gp = (str(resolve(gr['path'])), gr['sha256'])
        if gp not in go_ids:
            go_ids[gp] = 'GO' + str(len(go_ids)+1).zfill(3)
            go_docs[go_ids[gp]] = {'original_ref':gr,'literal':authority}
        matches = [(i,r) for i,r in enumerate(authority['rows']) if r['group_id'] == receipt['group_id']
                   and r['arguments_sha256'] == ar['sha256'] and resolve(r['arguments_path']) == resolve(ar['path'])]
        need(len(matches) == 1, 'Unique literal actual GO argument grant required')
        index, row = matches[0]; grant = (*gp,index)
        need(grant not in grant_ids and str(resolve(sr['path'])) not in seal_paths, 'Actual GO/preseal consumed twice')
        grant_ids.add(grant); seal_paths.add(str(resolve(sr['path'])))
        need(receipt['sha256'] == receipt['original_sha256'] and receipt['foreign_conditioning_pixels'] == 0
             and receipt['pixel_transforms'] == [], 'Actual native/foreign pixel boundary differs')
        for p in ('native_original_path','workspace_master_path'):
            need(str(resolve(receipt[p])) not in native_by_path, 'Duplicate actual native output path')
            native_by_path[str(resolve(receipt[p]))] = (receipt['group_id'],receipt['sha256'])
        calls.append({'original_ref':reference,'literal_receipt':receipt,'arguments':{'original_ref':ar,'literal':arguments},
                      'precall':{'original_ref':sr,'literal':seal},'GO_ref':go_ids[gp],
                      'actual_GO_row_pointer':'/rows/'+str(index),'classification':'own_correction' if own else 'initial'})
    need(len(initials) == 54 and set(initials.values()) == {1} and sum(c['classification']=='own_correction' for c in calls) == 61,
         'Exactly54 initial and61 own correction calls required')
    for call in calls:
        a = call['arguments']['literal']; r = call['literal_receipt']
        if a.get('referenced_image_paths'):
            need(native_by_path.get(str(resolve(a['referenced_image_paths'][0])),(None,None))[0] == r['group_id'],
                 'Own correction input lacks actual same-group predecessor')
    blocked = rd.doc(cfg['blocked_native_shas']); blocked_set = set(blocked['blocked_sha256s'])
    produced = {c['literal_receipt']['sha256'] for c in calls}; selected = {a['sha256'] for a in assets.values()}
    need(len(produced)==115 and len(selected)==54 and len(blocked_set)==len(blocked['rows'])==61
         and {r['sha256'] for r in blocked['rows']}==blocked_set==produced-selected,
         'Canonical61 blocked outputs must exactly partition all115 produced natives')
    need(Counter(r['decision'] for r in blocked['rows']) == {'REJECTED_DO_NOT_PUBLISH':60,'SUPERSEDED_WITHIN_BATCH_REQUIRES_CORRECTIVE_PUBLICATION':1},
         'Exact60 rejected plus1 actually published/superseded current-batch output required')
    need(all(r['ROOT_FULL_viewed'] is True and r['reasons'] for r in blocked['rows']), 'Canonical actual ROOT FULL/reasons required')
    superseded=[r for r in blocked['rows'] if r['decision']=='SUPERSEDED_WITHIN_BATCH_REQUIRES_CORRECTIVE_PUBLICATION']
    need(superseded[0]['sha256']=='16ee78e7294210c101c8da136406a1dc175938055cd5b1a7c6972896b96822ff' and superseded[0]['group_id']=='NEXT4-IK260-FOUR-FOLD',
         'Only documented incorrect published260 native may have superseded status')
    adoptions=[]; scopes=[]; native_index=[]; native_checks={r['group_id']:r for r in net['native_checks']}
    by_receipt={(str(resolve(c['original_ref']['path'])),c['original_ref']['sha256']):c for c in calls}
    for gid,a in sorted(assets.items()):
        need(a['asset_kind']=='new_generation' and native_checks[gid]['sha256']==a['sha256'], 'Selected native NET index differs')
        root=rd.doc(a['root_adoption']); adoptions.append({'group_id':gid,'original_ref':a['root_adoption'],'literal':root})
        if 'scope_adoption' in a:
            scopes.append({'group_id':gid,'original_ref':a['scope_adoption'],'literal':rd.doc(a['scope_adoption'])})
        call=by_receipt[(str(resolve(a['produced_receipt']['path'])),a['produced_receipt']['sha256'])]
        need(call['literal_receipt']['sha256']==a['sha256'], 'Selected literal receipt differs')
        native_index.append({'group_id':gid,'target_ids':a['target_ids'],'native_path':a['native_path'],
                             'native_original_path':a['native_original_path'],'native_original_sha256':a['sha256'],
                             'selected_receipt':a['produced_receipt'],'arguments_ref':call['arguments']['original_ref'],
                             'prompt':call['arguments']['literal']['prompt'],'technical':native_checks[gid],
                             'byte_proof_scope':'Frozen asset plus actual receipt/NET native check; builder does not read/copy image bytes'})
    need(len(adoptions)==54 and len(scopes)==7, 'Exact54 native adoptions plus7 separate scope adoptions required')
    owner=[]
    for reference in cfg['owner_publication_receipts']:
        r=rd.doc(reference); need(r==ledger['media'][r['item_id']], 'Actual final Owner receipt differs from frozen operation')
        owner.append({'original_ref':reference,'literal':r})
    need(len(owner)==210 and {r['literal']['item_id'] for r in owner}==targets, 'Exact210 actual Owner receipts required')
    erratum=rd.doc(cfg['within_batch_correction_authority']); history=rd.doc(cfg['within_batch_correction_history'])
    previous=[{'original_ref':r,'literal':rd.doc(r)} for r in erratum['prior_actual_owner_publication_receipts']]
    corrective=[{'original_ref':r,'literal':rd.doc(r)} for r in ledger['within_batch_image_corrections']]
    need(len(previous)==len(corrective)==history['operations_count']==16, 'Exact16 immutable superseded and corrective operations required')
    pairs=net['detail_and_gallery_body_checks']; protected_checks=net['protected_core_detail_checks']
    need(len(pairs)==420 and {(r['item_id'],r['locale']) for r in pairs}=={(u,l) for u in targets for l in ('ru','en')}, '420 actual gallery/detail witness pairs required')
    need(len(protected_checks)==24 and {(r['item_id'],r['locale']) for r in protected_checks}=={(u,l) for u in protected for l in ('ru','en')}, '24 actual protected DETAIL checks required')
    scope=targets|protected; scoped_lists={}
    for locale,key in (('ru','items_ru'),('en','items')):
        before={r['id']:r for r in baseline['global_public_census'][key]}; after={r['id']:r for r in net['global_public_census'][key]}
        need(scope <= set(before)&set(after), 'Scoped actual census rows absent')
        scoped_lists[locale]={'before':[before[u] for u in sorted(scope)],'after':[after[u] for u in sorted(scope)]}
    detail_before=[]
    for key in ('core_detail_baseline','external_candidate_detail_baseline'):
        doc=rd.doc(cfg[key])
        detail_before.extend(r for r in doc['detail_rows'] if r['item_id'] in scope)
    need(len(detail_before)==444 and {(r['item_id'],r['locale']) for r in detail_before}=={(u,l) for u in scope for l in ('ru','en')}, 'Scoped222 RUEN actual BEFORE DETAIL rows required')
    helper=rd.raw(cfg['public_helper']['path'],cfg['public_helper']['sha256'],code=True)
    standard_path=R/'backend/src/scale_model_collection/catalogue_illustration_visual_standard.py'
    standard=rd.raw(standard_path,STANDARD_SOURCE_SHA,code=True)
    # Each explicit runtime input read above must be in actual NET's original input pins.
    for p,digest in rd.pins.items():
        if p != str(resolve(vr['path'])):
            need(net['input_pins'].get(p)==digest, 'Explicit curated input absent/different in actual NET pins: '+Path(p).name)
    payload={}; files=[]
    def put_json(name,data,sources=()):
        cleaned=clean(data); raw=encoded(cleaned); privacy(raw)
        rel=(EVIDENCE/name).as_posix(); need(rel not in payload,'Duplicate output')
        payload[rel]=raw; files.append({'path':rel,'derived_sha256':sha(raw),'bytes':len(raw),'derived':True,
                                      'original_sources':[{'path_label':label(r['path']),'original_sha256':r['sha256']} for r in sources]})
    def put_code(name,raw,reference):
        derived=clean_text(raw.decode('utf-8')).replace('\r\n','\n').encode('utf-8'); privacy(derived,code=True)
        rel=(EVIDENCE/'runtime'/name).as_posix(); need(rel not in payload,'Duplicate output'); payload[rel]=derived
        files.append({'path':rel,'derived_sha256':sha(derived),'bytes':len(derived),'derived':derived!=raw,
                      'original_sources':[{'path_label':label(reference['path']),'original_sha256':reference['sha256']}]})
    put_json('frozen-ledger-proof-summary.json',{'original_ledger_ref':lr,'status':ledger['status'],
             'assets':len(assets),'operations':len(ledger['media']),'actual_call_receipts':len(attempts),
             'within_batch_replacements_count':16,'baseline_sha256':ledger['baseline_sha256'],
             'root_work_contract_sha256':ledger['root_work_contract_sha256'],
             'zero_mutation_counters':{k:ledger[k] for k in ('items_changed','existing_images_replaced','new_card_creations','deletions','merges','deployments')},
             'capture_refs_metadata_only':ledger['owner_ui_capture_refs'],
             'full_ledger_retained_ignored_not_duplicated':True,
             'actual_operations_export':'actual-Owner210-and-superseded16-history.json',
             'actual_calls_export':'actual-generation-calls115.json','selected_assets_export':'selected-native-index54.json'},[lr])
    put_json('final-ROOT-plan.json',plan,[cfg['positive_plan']])
    put_json('contract-and-core-scope.json',{'contract':contract,'core_scope':core},[cfg['root_work_contract'],contract['core_scope']])
    put_json('canonical-blocked61.json',blocked,[cfg['blocked_native_shas']])
    put_json('actual-generation-calls115.json',{'calls':calls,'count':115,'initial':54,'own_corrections':61},attempts)
    put_json('actual-generation-GO-authorities.json',go_docs,[v['original_ref'] for v in go_docs.values()])
    put_json('ROOT-native54-and-scope7-adoptions.json',{'native_adoptions':adoptions,'scope_adoptions':scopes},[v['original_ref'] for v in adoptions+scopes])
    put_json('selected-native-index54.json',native_index,[a['produced_receipt'] for a in assets.values()])
    put_json('actual-Owner210-and-superseded16-history.json',{'final_actual_owner_receipts':owner,'immutable_superseded_owner_receipts':previous,
             'actual_current_batch_corrections':corrective,'factual_erratum':erratum,'completed_correction_history':history,
             'superseded_asset_adoptions':ledger['superseded_asset_adoptions'],
             'capture_refs_only_no_session_payloads':ledger['owner_ui_capture_refs']},cfg['owner_publication_receipts']+[cfg['within_batch_correction_authority'],cfg['within_batch_correction_history']])
    summary={k:v for k,v in net.items() if not isinstance(v,(list,dict))}
    summary.update(full_verification_original_sha256=vr['sha256'],request_receipt_count=len(net['request_receipts']),
                   request_receipts_canonical_sha256=sha(encoded(net['request_receipts'])),
                   transport_recoveries_count=len(net['transport_recoveries']),whole4045_census_deliberately_not_copied=True)
    put_json('final-public-verification-summary.json',summary,[vr]); put_json('gallery-detail-body-witnesses420.json',{'paired_witnesses':pairs,'pair_count':420,'body_witnesses':840,'protected_detail_checks':protected_checks},[vr])
    put_json('scoped-before-after210-plus-protected12.json',{'target_ids':sorted(targets),'protected_ids':sorted(protected),
             'actual_RU_EN_list_rows':scoped_lists,'actual_scoped_before_DETAIL_rows':detail_before,
             'after_DETAIL_scope':'Actual final stable-field equality and aliases/media checked by NET; whole afterDETAIL projections are not reconstructed here. Retained witnesses are in gallery-detail-body-witnesses420.json.'},[cfg['baseline'],vr,cfg['core_detail_baseline'],cfg['external_candidate_detail_baseline']])
    put_json('final-binding.json',cfg,[br])
    declared={}
    def declared_refs(value,origin):
        if isinstance(value,dict):
            if isinstance(value.get('path'),str) and isinstance(value.get('sha256'),str) and SHA.fullmatch(value['sha256']):
                key=(value['path'],value['sha256']); declared.setdefault(key,set()).add(origin)
            for v in value.values(): declared_refs(v,origin)
        elif isinstance(value,list):
            for v in value: declared_refs(v,origin)
    for value,origin in [(plan,'finalROOTplan'),(adoptions,'nativeadoptions54'),(scopes,'scopeadoptions7'),(calls,'calls115'),(history,'correctionhistory')]: declared_refs(value,origin)
    fact_pins=[{'declared_path':p,'declared_original_sha256':s,'declared_in':sorted(o),
                'explicitly_read_by_builder':rd.pins.get(str(resolve(p)))==s,'referenced_payload_not_automatically_copied':True}
               for (p,s),o in sorted(declared.items())]
    put_json('source-facts-qualification-and-pin-manifest.json',{'qualifications':[{ 'group_id':g,'target_ids':a['target_ids'],
             'factual_scope':a.get('factual_scope',[]),'ROOT_native_adoption':a['root_adoption'],'separate_scope_adoption':a.get('scope_adoption')}
             for g,a in sorted(assets.items())],'declared_reference_metadata_only':fact_pins,
             'boundary':'No automatic dereference into source photos/PDFs/HTML/logs/raw census or other binary evidence; pins remain declared authority metadata.'})
    put_code('verify-final-runtime.py',runtime,cr); put_code('public-get-helper.py',helper,cfg['public_helper'])
    put_code('catalogue-illustration-visual-standard.py',standard,{'path':str(standard_path),'sha256':STANDARD_SOURCE_SHA})
    self_path=Path(__file__).resolve(); self_raw=self_path.read_bytes(); self_ref={'path':str(self_path),'sha256':sha(self_raw)}
    put_code('build-text-evidence.py',self_raw,self_ref)
    readme=('Bounded NEXT4 text evidence: 54 generated selected originals, 210 new final bindings,115 actual builtin calls, '
            '61 unselected outputs:60 rejected and1 superseded after16 within-batch corrective publications. Site1708 primaries after1498 baseline. '
            'All counts require actual NET PASS and exact input pins. No images, raw4045 census, HTML, private session payloads, signedURLs or credentials are included. '
            'Documentary WORK_NEXT4/REPO/GENERATED_IMAGES/USER_HOME labels are not usable replay paths. '
            'Prompts and literal JSON pointers stay unchanged; all derived output hashes are separate from original input hashes. '
            'The package records actual reviewed evidence, not one-command replay. ROOT alone executes/installs it after review.\n').encode()
    privacy(readme); rel=(EVIDENCE/'README.md').as_posix(); payload[rel]=readme
    files.append({'path':rel,'derived_sha256':sha(readme),'bytes':len(readme),'derived':True,'original_sources':[]})
    rd.stable()
    manifest={'schema':'NEXT4_BOUNDED_TEXT_EVIDENCE_MANIFEST_V1','status':'ACTUAL_NET_PASS_BOUND_TEXT_ONLY',
              'created_at_utc':datetime.now(timezone.utc).isoformat(),'counts':expected,'content_file_count':len(files),
              'files':files,'original_input_pins':[{'path_label':label(p),'original_sha256':s} for p,s in sorted(rd.pins.items())],
              'builder_original_sha256':self_ref['sha256'],'verification_original_sha256':vr['sha256'],
              'code_original_sha256':cr['sha256'],'binding_original_sha256':br['sha256'],'frozen_ledger_original_sha256':lr['sha256'],
              'all_payloads_bounded_text_only':True,'documentary_paths_not_replay_paths':True,'prompts_and_literal_JSON_pointers_unchanged':True,
              'raw_images_census_HTML_logpayload_signedURLs_credentials_included':False,'runtime_imported_or_executed':False,'HTTP_requests':0}
    mraw=encoded(clean(manifest)); privacy(mraw)
    for name,raw in payload.items(): privacy(raw,name.endswith('.py'))
    need(len(payload)<40,'Aggregation bound exceeded')
    output.parent.mkdir(parents=True,exist_ok=True); temp=Path(tempfile.mkdtemp(prefix='.next4-text-',dir=output.parent))
    try:
        for name,raw in {**payload,(EVIDENCE/'artifact-manifest.json').as_posix():mraw}.items():
            dest=temp/name; dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open('xb') as f:f.write(raw)
        rd.stable(); need(not output.exists(),'Output appeared concurrently'); temp.rename(output)
    except BaseException:
        shutil.rmtree(temp,ignore_errors=True); raise
    print(json.dumps({'status':'OWN_STAGING_READY_ROOT_INSTALL_SEPARATE','output':str(output),'files_including_manifest':len(payload)+1,
                      'manifest_sha256':sha(mraw),'counts':expected},ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError,KeyError,ValueError,TypeError,OSError,StopIteration) as error:
        raise SystemExit('CURATION_REFUSED: '+str(error)) from None
