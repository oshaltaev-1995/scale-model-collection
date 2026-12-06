#!/usr/bin/env python3
"""Build text-only FIXES248 evidence AFTER final anonymous PASS. Never uses HTTP.

This is deliberately not a publication tool. It refuses partial runs and writes
nothing until every final input and cross-binding has passed. See the adjacent
prepare-evidence-input-contract.json. Run once, from ROOT, after frozen PASS247.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from uuid import UUID

W = Path(__file__).resolve().parent
R = W.parents[1]
TOTAL, TARGETS, SELECTED, PRIMARY = 4046, 248, 247, 3336
LOCALES = ('ru', 'en')
FIVE = {'item_id', 'media_id', 'original_sha256', 'selection_fingerprint', 'publication_fingerprint'}
HEX = re.compile(r'[0-9a-f]{64}')
GRANT = re.compile(r'X-Amz-(?:Signature|Credential|Security-Token)|[?&](?:signature|sig|token|access_token|credential|grant|sid|s)=', re.I)
SECRET = re.compile(r'(?i)bearer\s+[A-Za-z0-9._~+/-]{12,}|\bsk-[A-Za-z0-9_-]{12,}|(?:authorization|cookie|set-cookie)\s*:\s*\S+')
SENSITIVE_KEYS = {'authorization', 'cookie', 'cookies', 'set-cookie', 'access_token', 'refresh_token', 'session_log', 'session_log_key', 'raw_session_log', 'raw_trace', 'trace_path', 'session_path'}
COPY_JSON = {
    'archive-intake.json': 'archive-intake.json',
    'scope-match.json': 'scope-match.json',
    'technical-raster248.json': 'technical-raster248.json',
    'qa-adoption-ledger.json': 'qa-adoption-ledger.json',
    'root-qa/reviews.json': 'root-qa-reviews.json',
    'root-qa/reference-receipts.json': 'root-qa-reference-receipts.json',
    'qa-a/rows.json': 'qa-a-rows.json',
    'qa-b/rows.json': 'qa-b-rows.json',
    'qa-c/rows.json': 'qa-c-rows.json',
    'corrections/ledger-qa-bfixes.json': 'correction-ledger-a.json',
    'corrections/ledger-secondaryfixes.json': 'correction-ledger-b.json',
    'corrections/independent-qa-c-current.json': 'independent-c-current.json',
    'corrections/independent-qa-c-final-summary.json': 'independent-c-final-summary.json',
    'accepted-publication-plan.json': 'accepted-publication-plan.json',
    'final-selected-qa-ledger.json': 'final-selected-qa-ledger.json',
    'owner5-evidence-scope.json': 'owner5-evidence-scope.json',
    'storage-cleanup.json': 'storage-cleanup.json',
    'storage-cleanup-extra.json': 'storage-cleanup-extra.json',
    'storage-final-snapshot.json': 'storage-final-snapshot.json',
}
REQUIRED = list(COPY_JSON) + [
    'archive/manifest.json', 'actual-before-public.json', 'actual-final-public.json',
    'publication-owner5.json', 'publication-owner5-final.json', 'owner-ui-output-witnesses.json',
    'verify-final.py', 'prepare-evidence-input-contract.json',
]


class Refused(RuntimeError):
    pass


def need(ok, message):
    if not ok:
        raise Refused(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode())


def now():
    return datetime.now(timezone.utc).isoformat()


def pairs_no_duplicates(items):
    result = {}
    for key, value in items:
        need(key not in result, 'Duplicate JSON object key')
        result[key] = value
    return result


def rows(value, label):
    result = value if isinstance(value, list) else value.get('rows') if isinstance(value, dict) else None
    need(isinstance(result, list) and all(isinstance(x, dict) for x in result), label + ': expected rows')
    return result


def uid(value):
    need(isinstance(value, str) and str(UUID(value)) == value, 'Invalid canonical UUID')
    return value


def digest(value):
    need(isinstance(value, str) and HEX.fullmatch(value), 'Invalid SHA/fingerprint')
    return value


def index(items, key, expected, label):
    result = {x[key]: x for x in items}
    need(len(items) == len(result) == expected, label + ': count/duplicates')
    return result


def timestamp(value):
    d = datetime.fromisoformat(value.replace('Z', '+00:00'))
    need(d.tzinfo is not None, 'Timestamp must have timezone')
    return d


def no_grants(value):
    text = json.dumps(value, ensure_ascii=False)
    need(not GRANT.search(text) and not SECRET.search(text), 'Signed/session URL or credential-like content in final evidence')


def safe(value):
    """Derived text copies omit session/auth fields and local host-specific roots.

    Original input bytes remain untouched and are pinned separately. Ordinary
    public source/item URLs are retained; URL session/grant queries are removed.
    """
    if isinstance(value, dict):
        return {k: safe(v) for k, v in value.items() if k.lower() not in SENSITIVE_KEYS}
    if isinstance(value, list):
        return [safe(v) for v in value]
    if isinstance(value, str):
        if SECRET.search(value):
            return '[credential-like content omitted]'
        value = re.sub(r'https?://[^\s\"<>]+', lambda m: '[session/grant URL omitted]' if GRANT.search(m.group(0)) else m.group(0), value)
        value = value.replace(str(R) + '/', '<repo>/')
        value = re.sub(r'/Users/[^/]+/\.codex/', '<CODEX_HOME>/', value)
        value = re.sub(r'/Users/[^/]+/Desktop/', '<OWNER_DESKTOP>/', value)
        return value
    return value


def local_path(value):
    p = Path(value)
    if not p.is_absolute():
        p = R / p if p.parts and p.parts[0] == 'work' else W / 'archive' / p if p.parts and p.parts[0] == 'masters' else W / p
    return p.resolve()


def load_inputs():
    pins, docs = {}, {}
    for name in REQUIRED:
        p = (W / name).resolve()
        need(p.is_relative_to(W.resolve()) and p.is_file(), 'Missing required local input: ' + name)
        raw = p.read_bytes()
        pins[name] = {'sha256': sha(raw), 'bytes': len(raw), 'local_path': str(p)}
        if name.endswith('.json'):
            docs[name] = json.loads(raw, object_pairs_hook=pairs_no_duplicates)
    pins['prepare-evidence.py'] = {'sha256': sha(Path(__file__).read_bytes()), 'bytes': Path(__file__).stat().st_size, 'local_path': str(Path(__file__).resolve())}
    return docs, pins


def verify_pins(pins):
    for name, pin in pins.items():
        need(sha(Path(pin['local_path']).read_bytes()) == pin['sha256'], 'Input changed during build: ' + name)


def unwrap_owner(raw):
    row = raw.get('receipt', raw)
    need(isinstance(row, dict) and set(row) == FIVE, 'Final Owner5 receipt must have exactly five literal fields')
    uid(row['item_id']); uid(row['media_id'])
    for k in FIVE - {'item_id', 'media_id'}:
        digest(row[k])
    return row



def literal_receipt(text):
    """Strict data parser for JSON or the UI's fixed-field JS object printout.

    No eval, JavaScript execution, escape decoding, property access or arbitrary
    values. The grammar matches the separately pinned capture contract.
    """
    try:
        return json.loads(text, object_pairs_hook=pairs_no_duplicates)
    except json.JSONDecodeError:
        need(text.startswith('{') and text.endswith('}'), 'Malformed literal UI receipt')
        field = re.compile(r"""\s*(n|item_id|media_id|original_sha256|selection_fingerprint|publication_fingerprint|rights_basis_display)\s*:\s*([0-9]{1,3}|'[^'\\]*'|"[^"\\]*")\s*(,|$)""")
        body, pos, row = text[1:-1], 0, {}
        while body[pos:].strip():
            match = field.match(body, pos)
            need(match is not None, 'Unsupported fixed-field JS literal')
            key, value, _ = match.groups()
            need(key not in row, 'Duplicate literal field')
            if key == 'n':
                need(re.fullmatch(r'[1-9][0-9]{0,2}', value), 'Invalid literal n')
                row[key] = int(value)
            else:
                need(value[0] in "\"'" and value[-1] == value[0], 'Literal value must be plain quoted string')
                row[key] = value[1:-1]
            pos = match.end()
        need(FIVE | {'n'} <= set(row) <= FIVE | {'n', 'rights_basis_display'}, 'Fixed object fields')
        return row


def generation_calls(a, b):
    calls = []
    for job in rows(a, 'A ledger'):
        count = job.get('attempt', 0)
        if count == 0:
            continue
        history = job.get('attempts', []) + [job]
        need(len(history) == count and {x['attempt'] for x in history} == set(range(1, count + 1)), 'A actual attempt history incomplete')
        for at in history:
            need(at.get('inputs') and at.get('prompt') and at.get('output_sha256'), 'A call lacks actual inputs/prompt/output')
            calls.append({'n': job['n'], 'item_id': job['item_id'], 'attempt': at['attempt'], 'ledger': 'correction-ledger-a.json', 'output_sha256': digest(at['output_sha256']), 'prompt': at['prompt'], 'inputs': at['inputs'], 'native_output_path': at.get('native_output_path'), 'scope': 'Actual builtin call recorded by executing agent'})
    need(isinstance(b.get('jobs'), list), 'B generation ledger jobs missing')
    for job in b['jobs']:
        attempts = job['attempts']
        need({at['attempt'] for at in attempts} == set(range(1, len(attempts) + 1)), 'B actual attempt sequence incomplete')
        for at in attempts:
            need(at.get('actual_dispatch_certified_in_this_session') is True and at.get('inputs') and at.get('args', {}).get('prompt') and at.get('output', {}).get('sha256'), 'B call lacks actual dispatch evidence')
            calls.append({'n': job['n'], 'item_id': job['item_id'], 'attempt': at['attempt'], 'ledger': 'correction-ledger-b.json', 'output_sha256': digest(at['output']['sha256']), 'prompt': at['args']['prompt'], 'inputs': at['inputs'], 'native_output_path': at['output'].get('generated_default_path'), 'scope': 'Actual builtin call recorded by executing agent'})
    need(len({(x['item_id'], x['attempt']) for x in calls}) == len(calls), 'Duplicate actual generation attempt')
    return calls


def validate(d, pins):
    f, b = d['actual-final-public.json'], d['actual-before-public.json']
    need(f.get('schema') == 'FIX248_FINAL_ANONYMOUS_VERIFICATION_V1' and f.get('status') == 'PASS_ANONYMOUS_READBACK', 'Requires final PASS_ANONYMOUS_READBACK')
    need(f.get('HTTP_requested') is True and f.get('HTTP_enabled') is True and f.get('verification_failures') == [], 'Final run is partial or has failures')
    need(f.get('authentication_or_cookies_used') is False and f.get('signed_urls_persisted') is False and f.get('production_mutations') == 0, 'Final anonymous provenance flags')
    no_grants(f)
    need(b.get('schema') == 'FIXES248_ACTUAL_ANONYMOUS_BASELINE_V1' and b.get('status') == 'CAPTURED_BINDINGS_CHECKED', 'Baseline schema/state')
    need(b.get('authentication_used') is False and b.get('production_mutations') == 0 and b.get('signed_URLs_persisted') is False, 'Baseline provenance flags')
    no_grants(b)
    need(f.get('baseline_sha256') == pins['actual-before-public.json']['sha256'] and f.get('manifest_sha256') == pins['archive/manifest.json']['sha256'], 'Final baseline/manifest pins differ')
    local_pins = f.get('local_input_pins', {})
    for name in ['actual-before-public.json', 'archive/manifest.json', 'accepted-publication-plan.json', 'publication-owner5-final.json', 'final-selected-qa-ledger.json', 'verify-final.py']:
        need(local_pins.get(str((W / name).resolve())) == pins[name]['sha256'], 'Final verifier did not pin current ' + name)
    for ordinal, (name, expected) in enumerate(local_pins.items()):
        p = Path(name)
        need(p.is_file() and sha(p.read_bytes()) == digest(expected), 'Final pinned local dependency changed/missing: ' + p.name)
        pins['verifier-dependency-' + str(ordinal)] = {'sha256': expected, 'bytes': p.stat().st_size, 'local_path': str(p.resolve()), 'scope': 'Rehashed through final evidence commit; bytes not copied unless listed as text output'}
    intake, match = d['archive-intake.json'], d['scope-match.json']
    need(intake.get('rows') == TARGETS and intake.get('unique_item_ids') == TARGETS and intake.get('CRC_all_PASS') is True and intake.get('CSV_manifest_evidence_ID_sets_equal') is True, 'Archive intake integrity')
    need(intake['archive_sha256'] == b['archive_sha256'], 'Archive intake/baseline mismatch')
    need(match.get('status') == 'PASS' and match.get('actual_unique_UUIDs') == TARGETS and match.get('missing') == [] and match.get('extra') == [], 'Scope match failed')
    scope = index(d['archive/manifest.json']['replacements'], 'item_id', TARGETS, 'Manifest')
    byn = index(list(scope.values()), 'n', TARGETS, 'Manifest n')
    need(set(byn) == set(range(1, 249)), 'Manifest n scope')
    for u in scope:
        uid(u)
    technical = index(rows(d['technical-raster248.json'], 'Original raster QA'), 'item_id', TARGETS, 'Original raster QA')
    need(set(technical) == set(scope), 'Original raster UUID coverage')
    for u, t in technical.items():
        need(t['n'] == scope[u]['n'] and t['sha256'] == scope[u]['master_sha256'] and t['metrics']['exact_canvas'] is True and t['metrics']['opaque_canvas'] is True, 'Original raster SHA/canvas mismatch')
    delegated = sum((rows(d[name], name) for name in ['qa-a/rows.json', 'qa-b/rows.json', 'qa-c/rows.json']), [])
    delegated_byid = index(delegated, 'item_id', 238, 'Original delegated QA')
    need(set(delegated_byid) == {u for u, r in scope.items() if r['n'] <= 238}, 'Original delegated QA scope')
    for u, q in delegated_byid.items():
        need(q.get('n', q.get('archive_n')) == scope[u]['n'] and q['master']['sha256'] == scope[u]['master_sha256'], 'Original QA n/UUID/master binding')
    root_reviews = rows(d['root-qa/reviews.json'], 'ROOT review')
    root_by_n = index(root_reviews, 'n', 10, 'ROOT review')
    need(set(root_by_n) == set(range(239, 249)) and all(x['decision'] == 'ACCEPT_WITH_LIMITS' and x['FULL_master'] is True and bool(x['FULL_photos']) for x in root_reviews), 'ROOT10 full-review scope/decision')
    adoption = index(rows(d['qa-adoption-ledger.json'], 'QA adoption'), 'item_id', TARGETS, 'QA adoption')
    need(set(adoption) == set(scope), 'QA adoption248 coverage')
    plan = index(rows(d['accepted-publication-plan.json'], 'Plan'), 'item_id', SELECTED, 'Plan')
    qa = index(rows(d['final-selected-qa-ledger.json'], 'Final QA'), 'item_id', SELECTED, 'Final QA')
    held = set(scope) - set(plan)
    need(set(plan) == set(qa) and held == {byn[5]['item_id']} and set(plan) <= set(scope), '247 selected + only n5 HOLD partition')
    need(f.get('target_count') == TARGETS and f.get('selected_count') == SELECTED and set(f.get('HOLD_unpublished_ids', [])) == held and len(f['HOLD_unpublished_ids']) == 1, 'Final selected/HOLD scope')
    for u, row in plan.items():
        need(row['n'] == scope[u]['n'] and qa[u]['n'] == row['n'], 'Selected n-to-UUID mismatch')
        need(qa[u].get('status', qa[u].get('qa_decision')) in ('ACCEPT', 'ACCEPT_WITH_LIMITS') and row.get('status', row.get('qa_decision')) in ('ACCEPT', 'ACCEPT_WITH_LIMITS'), 'Unaccepted selected row')
        need(qa[u]['master_sha256'] == row['master_sha256'], 'Selected QA master mismatch')
        master = row['master']['path'] if isinstance(row['master'], dict) else row['master']
        p = local_path(master)
        need(p.is_relative_to(W.resolve()) and p.is_file() and sha(p.read_bytes()) == digest(row['master_sha256']), 'Selected actual master hash/path mismatch')
    owner_rows = rows(d['publication-owner5-final.json'], 'Final Owner5')
    owners = index([unwrap_owner(x) for x in owner_rows], 'item_id', SELECTED, 'Final Owner5')
    need(set(owners) == set(plan) and len({x['media_id'] for x in owners.values()}) == SELECTED, 'Owner5 UUID/media coverage')
    for raw in owner_rows:
        row = unwrap_owner(raw)
        need(set(raw) == {'n', 'receipt'} and raw['n'] == scope[row['item_id']]['n'], 'Final Owner5 must be {n,receipt:exact5}')
        need(row['original_sha256'] == plan[row['item_id']]['master_sha256'] and row['media_id'] != scope[row['item_id']]['old_media_id'], 'Owner5 new binding/original SHA mismatch')
    working = rows(d['publication-owner5.json'], 'Working Owner5')
    work_byid = index(working, 'item_id', SELECTED, 'Completed working Owner5')
    for u, row in owners.items():
        need({k: work_byid[u][k] for k in FIVE} == row, 'Working/final Owner5 fields differ')
    witnesses = {}
    for w in rows(d['owner-ui-output-witnesses.json'], 'Witnesses'):
        literal = literal_receipt(w['actual_CUA_output_receipt'])
        if isinstance(literal, list):
            need(len(literal) == 5 and type(literal[0]) is int and literal[0] in byn, 'Literal Owner5 array shape')
            n = literal[0]
            row = dict(zip(['item_id', 'media_id', 'original_sha256', 'selection_fingerprint', 'publication_fingerprint'], [byn[n]['item_id']] + literal[1:]))
        else:
            need(isinstance(literal, dict) and FIVE | {'n'} <= set(literal) <= FIVE | {'n', 'rights_basis_display'}, 'Literal object shape')
            row = {k: literal[k] for k in FIVE}
            n = literal.get('n', scope[row['item_id']]['n'])
        u = row['item_id']
        need(u in owners and w['item_id'] == u and w['n'] == n == plan[u]['n'], 'Witness UUID/n scope')
        need(row == owners[u], 'Conflicting literal Owner5 witness')
        no_grants(w['actual_CUA_output_receipt'])
        need('http' not in w['actual_CUA_output_receipt'].lower(), 'Unexpected URL in UI receipt')
        item = {k: w[k] for k in ['item_id', 'n', 'call_id', 'source_timestamp', 'trace_ordinal', 'actual_CUA_output_receipt', 'source_type', 'argument_sha256', 'entire_output_sha256']}
        digest(item['argument_sha256']); digest(item['entire_output_sha256'])
        item['exact_five'] = row
        if u in witnesses:
            need(witnesses[u]['exact_five'] == row, 'Conflicting duplicate witness')
        else:
            witnesses[u] = item
    need(set(witnesses) == set(plan), 'Literal UI witness coverage must equal247 selected UUIDs')
    before, after, census = {}, {}, []
    for loc in LOCALES:
        before[loc] = index(b['global_census'][loc], 'id', TOTAL, 'Before census ' + loc)
        after[loc] = index(f['global_census'][loc], 'id', TOTAL, 'Final census ' + loc)
        need(set(before[loc]) == set(after[loc]), 'Global UUID census changed')
        need(sum(bool(x['primary_image']) for x in before[loc].values()) == sum(bool(x['primary_image']) for x in after[loc].values()) == PRIMARY, 'Global primary count changed')
        summary = f['global_census_summary'][loc]
        need(summary['total'] == TOTAL and summary['primary_count'] == PRIMARY and summary['projection_sha256'] == canonical(f['global_census'][loc]), 'Final census summary hash/count mismatch')
    need(set(before['ru']) == set(before['en']), 'RU/EN global UUID mismatch')
    for u in sorted(before['ru']):
        witness = {'item_id': u, 'selected': u in plan, 'locales': {}}
        for loc in LOCALES:
            old, new = before[loc][u], after[loc][u]
            om, nm = ({k: v for k, v in x.items() if k != 'primary_image'} for x in [old, new])
            need(om == nm, 'Global metadata changed')
            need(u in plan or old == new, 'Unselected global primary changed')
            if u in plan:
                need(new['primary_image']['media_id'] == owners[u]['media_id'], 'Global primary differs from Owner5')
            witness['locales'][loc] = {'metadata_unchanged_sha256': canonical(om), 'before_primary_sha256': canonical(old['primary_image']), 'after_primary_sha256': canonical(new['primary_image']), 'before_media_id': (old['primary_image'] or {}).get('media_id'), 'after_media_id': (new['primary_image'] or {}).get('media_id')}
        census.append(witness)
    old_details = {(x['item_id'], x['locale']): x for x in b['target_detail_rows']}
    old_gallery = index(b['target_gallery_bodies'], 'item_id', TARGETS, 'Baseline gallery')
    need(len(b['target_detail_rows']) == len(old_details) == 496 and set(old_details) == {(u, l) for u in scope for l in LOCALES}, 'Baseline detail scope')
    checks = f['target_detail_and_body_checks']
    checkmap = {(x['item_id'], x['locale']): x for x in checks}
    need(len(checks) == len(checkmap) == 496 and set(checkmap) == set(old_details) and all(x['status'] == 'VERIFIED' for x in checks), '496 complete verified target checks')
    flat = {}
    for (u, loc), check in checkmap.items():
        published = u in plan
        need(check['publication_state'] == ('PUBLISHED' if published else 'HOLD_UNPUBLISHED'), 'Target publication state mismatch')
        need(check.get('metadata_aliases_timestamps_exact') is True and check.get('primary_binding_checked') is True, 'Target metadata/binding check missing')
        old, new = old_details[u, loc]['projection'], check['detail_projection']
        need({k: v for k, v in old.items() if k != 'primary_image'} == {k: v for k, v in new.items() if k != 'primary_image'}, 'Target own-endpoint metadata changed')
        need(not published or check['actual_Owner5'] == owners[u], 'Target actual Owner5 differs')
        if not published:
            need(new == old, 'n5 HOLD detail changed')
        for kind, body in check['image_bodies'].items():
            need(kind in ('detail', 'gallery') and body['item_id'] == u and body['locale'] == loc and body['kind'] == kind, 'Body key identity')
            size = [1536, 1024] if kind == 'detail' else [960, 640]
            need(body['dimensions'] == size and body['content_type'] == 'image/webp' and body['format'] == 'WEBP' and body['opaque'] is True and body['single_frame'] is True and body.get('authenticated') is False, 'Actual body raster/anonymous contract')
            if published:
                mae = body.get('MAE_RGB_0_255')
                need(body['strict_published_contract_applied'] is True and body['no_EXIF_XMP'] is True and type(mae) in (float, int) and math.isfinite(mae) and 0 <= mae <= 4 and body['master_sha256'] == plan[u]['master_sha256'], 'Published body comparison contract')
            else:
                expected = old_details[u, 'ru']['body']['sha256'] if kind == 'detail' else old_gallery[u]['sha256']
                need(body['sha256'] == expected, 'n5 HOLD actual body changed')
            flat[u, loc, kind] = body
    body_rows = f['image_body_receipts']
    reported = {(x['item_id'], x['locale'], x['kind']): x for x in body_rows}
    need(len(flat) == len(body_rows) == len(reported) == 992 and reported == flat, '992 actual unique body receipts')
    need(f['decoded_image_body_GET_count'] == 992 and f['JSON_GET_count'] == len(f['JSON_GET_receipts']) == 1076, 'Full final GET counts')
    need(Counter(x['publication_state'] for x in checks) == {'PUBLISHED': 494, 'HOLD_UNPUBLISHED': 2}, 'Published/HOLD locale counts')
    for u in scope:
        for kind in ('detail', 'gallery'):
            need(flat[u, 'ru', kind]['sha256'] == flat[u, 'en', kind]['sha256'], 'RU/EN same-kind body SHA differs')
    for key in ['all_4046_metadata_and_all_unpublished_primaries_exact_RUEN', 'all_248_target_DETAIL_metadata_exact_RUEN', 'published_actual_Owner5_media_and_original_SHA_bound_to_PNG', 'published_detail_gallery_static_opaque_no_EXIF_XMP_MAE_at_most_4', 'HOLD_unpublished_primary_and_actual_body_SHA_unchanged_RUEN', 'RUEN_detail_and_gallery_body_SHA_equal']:
        need(f.get(key) is True, 'Final proof flag missing: ' + key)
    cc = d['corrections/independent-qa-c-current.json']
    corrected_qa = {x['item_id']: x for x in cc['rows']}
    need(corrected_qa[byn[5]['item_id']]['status'] == 'HOLD', 'n5 independent HOLD missing')
    n5job = next(j for j in d['corrections/ledger-secondaryfixes.json']['jobs'] if j['n'] == 5)
    n5ats = {at['attempt']: at for at in n5job['attempts']}
    need(n5job['status'] == 'HOLD' and set(n5ats) == {1, 2, 3, 4, 5} and n5job.get('selected_output') is None, 'n5 final five-attempt history/HOLD changed')
    latest_n5_sha = n5ats[5]['output']['sha256']
    need(latest_n5_sha == '0a7d48849d809c5cd275a4aac06aaf79a2618172901deeb7b136fce9bcab4c3e' and latest_n5_sha == corrected_qa[byn[5]['item_id']]['reviewed_sha256'], 'n5 latest05 independent review SHA differs')
    need(len(n5ats[5]['inputs']) == 1 and n5ats[5]['inputs'][0]['sha256'] == n5ats[3]['output']['sha256'], 'n5 attempt05 must have ONLY finished03 artwork input')
    need(len(n5ats[3]['inputs']) == 2 and all(r['path'].lower().endswith(('.jpg', '.jpeg')) for r in n5ats[3]['inputs']), 'n5 parent03 two actual photo inputs missing')
    n5 = {'status': 'HOLD', 'latest_attempt': 5, 'latest_subject_finding': 'Tiny native-full designation not reliably260;260/230 ambiguous. Do not assert exact230 in05.', 'attempt03_width': n5ats[3]['output']['technical_and_visual_qa']['advisory_width_ratio'], 'attempt04_width': n5ats[4]['output']['technical_and_visual_qa']['advisory_width_ratio'], 'attempt05_width': n5ats[5]['output']['technical_and_visual_qa']['advisory_width_ratio'], 'attempt03_sha256': n5ats[3]['output']['sha256'], 'attempt04_sha256': n5ats[4]['output']['sha256'], 'attempt05_sha256': latest_n5_sha, 'attempt05_actual_visual_inputs': n5ats[5]['inputs'], 'physical_photos_dispatched_in05': False, 'parent03_actual_photo_inputs': n5ats[3]['inputs'], 'independent_current_review': corrected_qa[byn[5]['item_id']]}
    original_count, corrected = 0, []
    for u, row in plan.items():
        if row['master_sha256'] == scope[u]['master_sha256']:
            original_count += 1
        else:
            need(u in corrected_qa and corrected_qa[u]['status'] == 'ACCEPT_WITH_LIMITS' and corrected_qa[u]['reviewed_sha256'] == row['master_sha256'], 'Correction lacks matching independent current QA')
            corrected.append(u)
    need(original_count == 230 and len(corrected) == 17, 'Expected actual230 supplied +17 corrected partition')
    calls = generation_calls(d['corrections/ledger-qa-bfixes.json'], d['corrections/ledger-secondaryfixes.json'])
    for c in calls:
        c['selected_for_publication'] = c['item_id'] in plan and c['output_sha256'] == plan[c['item_id']]['master_sha256']
    selected_calls = [c for c in calls if c['selected_for_publication']]
    need(len(selected_calls) == len(corrected) and {c['item_id'] for c in selected_calls} == set(corrected), 'Actual calls/selected correction partition')
    cleanup, extra, disk = (d[n] for n in ['storage-cleanup.json', 'storage-cleanup-extra.json', 'storage-final-snapshot.json'])
    need(cleanup['errors'] == extra['errors'] == [] and cleanup['no_user_data_deleted'] is True and extra['no_unique_user_input_or_active_data_deleted'] is True and extra['no_overlap_previous_cleanup'] is True and extra['all_deleted_paths_verified_absent'] is True, 'Cleanup evidence incomplete')
    removed = cleanup['deleted_allocated_bytes'] + extra['deleted_allocated_bytes']
    need(removed == extra['combined_with_prior_deleted_allocated_bytes'], 'Cleanup sum differs')
    need(type(disk['filesystem_available_bytes']) is int and disk['filesystem_available_bytes'] >= 0 and isinstance(disk['source'], str) and bool(disk['source']), 'Final disk observation malformed')
    need(timestamp(disk['at_utc']) >= max(timestamp(cleanup['at_utc']), timestamp(extra['at_utc'])) and timestamp(disk['at_utc']) <= datetime.now(timezone.utc), 'Disk snapshot must be actual post-cleanup observation')
    verify_pins(pins)
    return dict(scope=scope, plan=plan, owners=owners, witnesses=list(witnesses.values()), held=held, before=before, after=after, census=census, checks=checks, calls=calls, corrected=corrected, original_count=original_count, removed=removed, disk=disk, final=f, baseline=b, n5=n5)


def report(x, pins):
    f, disk = x['final'], x['disk']
    calls, chosen = len(x['calls']), sum(c['selected_for_publication'] for c in x['calls'])
    gib = x['removed'] / 2**30
    return f'''# FIXES248 — замена иллюстраций и проверка публикации

[Текстовый пакет доказательств](../evidence/FIXES248-20261206/README.md).

Опубликованы **247 замен основных изображений** существующих карточек: **230 мастеров поставки и 17 исправленных мастеров**. Итоговый анонимный readback — **PASS_ANONYMOUS_READBACK**, ошибок — **0**. План и QA сами по себе не считались публикацией: итог подтверждён 247 нормализованными пяти-полевыми квитанциями Owner5, подкреплёнными буквальными UI-выводами, и фактическим публичным чтением в RU/EN. В массивах UI напечатаны n и четыре непрозрачных значения; UUID привязан к n по закреплённому manifest после проверки UUID самим UI-helper.

В исходном архиве 248 PNG. Для 247 выбранных оригиналов проверены точные SHA, непрозрачный PNG 1536×1024, отдельные предметные признаки и фактические фотографии; новый WebP не выдан за исходный PNG. Полный каталог сохранил **4046 UUID** и **3336 основных изображений** в каждой локали. Метаданные, алиасы, даты и UUID всех карточек сверены с собственными endpoint-срезами; у 3799 невыбранных карточек сохранены и прежние основные изображения. Новых карточек, объединений, изменений приложения или деплоя нет.

## Фактическая проверка публикации

Проверено **496 пар карточка/локаль**: 494 опубликованные и две проверки единственного HOLD. Получены и разобраны **992 тела изображений**: 988 опубликованных и четыре прежних тела HOLD. JSON GET — {f['JSON_GET_count']}; фактических восстановлений транспорта — {len(f['transport_recoveries'])}. Detail имеет 1536×1024, gallery — 960×640; опубликованные тела — статические непрозрачные WebP без EXIF/XMP, MAE к выбранному PNG не выше4. Для каждой позиции SHA RU/EN совпадает отдельно для detail и gallery. Числа включают удержанную позицию и не означают992 новых публикации.

Интервал итоговой проверки: `{f['started_at_utc']}` — `{f['completed_at_utc']}`. Это последовательный публичный срез, а не атомарный снимок БД. Публичные проекции не раскрывают оригинал загрузки или непрозрачные fingerprints: их связь с выбранными PNG доказывают фактические квитанции Owner UI. Поля, доступные только владельцу, не объявлены проверенными анонимным API. Выбор «Сгенерированная иллюстрация» подтверждается отдельным Owner UI workflow; текст display не является шестым полем квитанции.

## Исправления и единственный HOLD

Журналы фактически выполненных встроенных вызовов дают **{calls} вызовов**: {chosen} выбранных исправленных результатов и {calls-chosen} промежуточных/отклонённых результатов. Эти числа вычислены по сохранённым попыткам и SHA, а не взяты из плана. Промпты, роли, SHA и выбранные результаты записаны; журналы различают фактические фото-входы и правки готовой иллюстрации. Вызов05 для удержанной позиции использовал только готовый PNG03, без прямой передачи фотографий. Предметная приёмка отделена от растровой и повторена независимо. У №131 исходные пять наружных окон до сочленения и четыре после него уже совпадали с источником; ошибочный HOLD снят без генерации.

**№5, белый Икарус‑260, остаётся HOLD и не опубликован.** Попытка03 дала однозначную надпись260, но заняла{x['n5']['attempt03_width']*100:.2f}% ширины и не прошла приёмку по масштабу. Попытка04 вернула размер в диапазон{x['n5']['attempt04_width']*100:.2f}%, но надпись снова стала230. Последняя попытка05 дала{x['n5']['attempt05_width']*100:.2f}% ширины, однако мелкий средний знак не позволяет надёжно подтвердить260: чтение260/230 неоднозначно. Это не утверждение, что в05 точно написано230. В05 единственным фактическим визуальным входом был готовый PNG03; физические фотографии непосредственно в05 не передавались. Родитель03 был получен с двумя фактически переданными точными фотографиями, которые повторно просмотрены при независимой проверке05. Ни один результат не выбран. Прежняя привязка и фактические тела detail/gallery №5 сохранены в обеих локалях.

У остальных иллюстраций сохранены индивидуальные оговорки о крошечных надписях, оттенках и невидимой конструкции. Разрешённое владельцем исключение для сфотографированного короткого капота MiniGrad не стало доказательством геометрии полноразмерного ЗИЛ‑133ГЯ. Происхождение оригинальной поставки ПРО и её прежние dispatch/attempts остаются заявлениями внешнего отчёта; фактическое выполнение тех внешних генераций здесь не аттестовано.

## Очистка и состояние диска

По двум фактическим журналам удалено **{x['removed']:,} байт ({gib:.2f} GiB)** воспроизводимых кэшей и производных файлов, без пересечения списков. Уникальные входы, мастера, фотографии, архив и активные данные сохранены. Docker volumes/images/containers не очищались; build cache измерен как0B и не удалялся. Свободное место — **{disk['filesystem_available_bytes']:,} байт ({disk['filesystem_available_bytes']/2**30:.2f} GiB)** в отдельном наблюдении `{disk['at_utc']}`, источник: {disk['source']}. Это наблюдение в указанное время, а не гарантированное текущее свободное место; изменение свободного места не подменяет сумму удалённых выделенных байтов.

Пакет содержит только текстовые JSON, Markdown и Python: индивидуальные QA, выбранные привязки, фактические квитанции и безопасные witnesses, компактную перепись4046 UUID в обеих локалях и суммы очистки. PNG, фотографии, ZIP, сырые session logs, auth/cookies и signed URLs не включены. Полные исходные глобальные срезы остаются локальными pinned-входами: в пакете сохранены их SHA и компактные производные свидетели. Автономный повторный HTTP-запуск без этих локальных файлов и оригиналов не обещается. Верификатор и сборщик включены как текст; их SHA и полный список источников находятся в manifest.

Исходный baseline SHA: `{pins['actual-before-public.json']['sha256']}`. Итоговый readback SHA: `{pins['actual-final-public.json']['sha256']}`. Эти контрольные суммы относятся к фактически прочитанным локальным файлам; тела публикации и квитанции сохранены отдельно от текста плана.
'''


def build(d, pins, x, output, report_path):
    need(not output.exists() and not report_path.exists(), 'Refuse existing evidence/report overwrite')
    output.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_temp = report_path.with_name('.' + report_path.name + '.pending')
    need(not report_temp.exists(), 'Stale report temp exists')
    temp = Path(tempfile.mkdtemp(prefix='.FIXES248-20261206-', dir=output.parent))
    written = []
    report_published = False
    owns_report_temp = False
    owns_output = False
    try:
        def write(name, value):
            path = temp / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if not isinstance(value, str):
                value = json.dumps(safe(value), ensure_ascii=False, indent=2) + '\n'
            no_grants(value)
            path.write_text(value, encoding='utf-8', newline='\n')
            written.append({'path': name, 'sha256': sha(path.read_bytes()), 'bytes': path.stat().st_size})
        for source, target in COPY_JSON.items():
            write(target, d[source])
        write('archive-manifest-identity.json', {'source_sha256': pins['archive/manifest.json']['sha256'], 'rows': [{'n': r['n'], 'item_id': u, 'catalogue': r['catalogue'], 'name': r['name'], 'old_media_id': r['old_media_id'], 'old_body_sha256': r['old_body_sha256'], 'provided_master': r['master'], 'provided_master_sha256': r['master_sha256']} for u, r in x['scope'].items()]})
        write('publication-owner5-final.json', [{'n': x['plan'][u]['n'], 'receipt': x['owners'][u]} for u in sorted(x['owners'], key=lambda u: x['plan'][u]['n'])])
        write('owner-ui-literal-witnesses.json', {'source_sha256': pins['owner-ui-output-witnesses.json']['sha256'], 'unique_item_count': len(x['witnesses']), 'scope': 'Actual compact CUA outputs, not raw session logs; array first field n bound to pinned manifest UUID. Display rights label is outside literal five.', 'rows': sorted(x['witnesses'], key=lambda r: r['n'])})
        write('global-identity-census.json', {'source_before_sha256': pins['actual-before-public.json']['sha256'], 'source_final_sha256': pins['actual-final-public.json']['sha256'], 'rows': x['census'], 'scope': '4046 unique UUIDs; each RU/EN metadata hash unchanged; before/after primary hashes and media UUIDs. Full source projections remain local pinned inputs.'})
        b = x['baseline']
        write('actual-before-selected.json', {k: v for k, v in b.items() if k != 'global_census'})
        write('actual-final-selected.json', {k: v for k, v in x['final'].items() if k not in ('global_census', 'local_input_pins')})
        write('generation-calls.json', {'scope': 'New actual builtin correction calls only. Original supplied PRO lineage remains declared, not independently dispatch-attested.', 'call_count': len(x['calls']), 'selected_corrected_results': len(x['corrected']), 'intermediate_or_rejected_results': len(x['calls']) - len(x['corrected']), 'rows': x['calls']})
        write('n5-HOLD-lineage.json', x['n5'])
        write('cleanup-summary.json', {'deleted_allocated_bytes': x['removed'], 'deleted_allocated_GiB': round(x['removed']/2**30, 6), 'inputs': [{**pins[n], 'name': n} for n in ['storage-cleanup.json', 'storage-cleanup-extra.json']], 'final_disk_observation': x['disk'], 'scope': 'Allocated bytes removed and filesystem available bytes are different measurements.'})
        write('scripts/verify-final.py', (W / 'verify-final.py').read_text())
        write('scripts/prepare-evidence.py', Path(__file__).read_text())
        readme = '# FIXES248 — текстовые доказательства\n\n247 фактически опубликованных замен:230 мастеров поставки+17 исправленных;1HOLD №5.\n\n`actual-final-selected.json` содержит полный итог проверок496 пар и992 тел без signed URLs; `publication-owner5-final.json` —247 точных пяти-полевых квитанций. План не является доказательством публикации. `global-identity-census.json` — компактный производный свидетель4046 UUID в RU/EN; SHA полных локальных исходников закреплены в `manifest.json`. Индивидуальные QA и журналы вызовов сохраняют предметные признаки и ограничения.\n\nПакет содержит только текст. Полные pinned-глобальные срезы, исходные изображения и helper из прежней локальной кампании не скопированы; автономная повторяемость HTTP без них не заявляется. Исходная внешняя ПРО-генерация объявлена поставщиком, а не засвидетельствована нашими вызовами.\n'
        write('README.md', readme)
        report_text = report(x, pins)
        no_grants(report_text)
        with report_temp.open('x', encoding='utf-8', newline='\n') as stream:
            owns_report_temp = True
            stream.write(report_text)
        verify_pins(pins)
        manifest = {'schema': 'FIXES248_TEXT_EVIDENCE_V1', 'status': 'PASS_ANONYMOUS_READBACK_EVIDENCE_FROZEN', 'built_at_utc': now(), 'selected_count': SELECTED, 'supplied_original_count': x['original_count'], 'corrected_master_count': len(x['corrected']), 'HOLD_n': [5], 'generation_calls_calculated': len(x['calls']), 'selected_generation_results': len(x['corrected']), 'unselected_generation_results': len(x['calls'])-len(x['corrected']), 'verification_failures': 0, 'input_pins': safe(pins), 'output_files': written, 'report': {'path': str(report_path.relative_to(R)), 'sha256': sha(report_temp.read_bytes()), 'bytes': report_temp.stat().st_size}, 'original_inputs_untouched': True, 'raw_images_archives_session_logs_credentials_signed_urls_included': False, 'standalone_HTTP_reproduction_claimed': False}
        write('manifest.json', manifest)
        for entry in written:
            need(sha((temp / entry['path']).read_bytes()) == entry['sha256'], 'Evidence output SHA mismatch')
        verify_pins(pins)
        need(not output.exists() and not report_path.exists(), 'Output appeared during build')
        os.link(report_temp, report_path)  # Atomic no-replace creation.
        report_published = True
        output.mkdir()  # Exclusive ownership; no existing package is overwritten.
        owns_output = True
        for source in sorted(temp.rglob('*')):
            if source.is_file() and source.name != 'manifest.json':
                destination = output / source.relative_to(temp)
                destination.parent.mkdir(parents=True, exist_ok=True)
                os.link(source, destination)
        verify_pins(pins)
        os.link(temp / 'manifest.json', output / 'manifest.json')  # Completion marker last.
        report_temp.unlink()
        owns_report_temp = False
        shutil.rmtree(temp)
        return manifest
    except BaseException:
        if temp.exists():
            shutil.rmtree(temp)
        if owns_report_temp and report_temp.exists():
            report_temp.unlink()
        if owns_output and output.exists():
            shutil.rmtree(output)
        if report_published and report_path.exists():
            report_path.unlink()
        raise


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--build', action='store_true', required=True, help='Build only after actual final PASS247; no network calls')
    args = p.parse_args(argv)
    d, pins = load_inputs()
    x = validate(d, pins)
    output = R / 'docs/renovation-2026/evidence/FIXES248-20261206'
    report_path = R / 'docs/renovation-2026/reports/2026-12-06-FIXES248-PUBLICATION.md'
    result = build(d, pins, x, output, report_path)
    print(json.dumps({'status': result['status'], 'selected': SELECTED, 'report': str(report_path), 'evidence': str(output), 'generation_calls_calculated': result['generation_calls_calculated']}, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        message = re.sub(r'https?://\S+', '[URL omitted]', str(error))
        print('EVIDENCE_BUILD_REFUSED: ' + message, file=sys.stderr)
        raise SystemExit(1) from None
