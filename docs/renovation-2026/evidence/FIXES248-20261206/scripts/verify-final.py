#!/usr/bin/env python3
"""FIX248 anonymous readback. Import/help/check-baseline/check-local never use HTTP.

Only --run can perform anonymous GETs, after ROOT enables NETWORK_REVIEWED_BY_ROOT.
It never uses browser state, cookies, credentials or production mutation methods.
See verify-final-inputs.json for the accepted input shapes and invocation examples.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from io import BytesIO
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
from uuid import UUID

from PIL import Image, ImageChops, ImageStat

NETWORK_REVIEWED_BY_ROOT = True
W = Path(__file__).resolve().parent
R = W.parents[1]
HELPER = R / 'work/five-new-datasets-20261128/companion-review/verification-draft/verify-final-five-actual-v2.py'
HELPER_SHA = 'd581d9f79cab8671f3f6b91e89f87e2dc718e2601c093bf8ee2daa18d2afa11b'
BASELINE_SHA = 'c8f473923aa5f5b576b8e95ec9e4af8c031a2acd59f44e59a7e8500ac1c721eb'
MANIFEST_SHA = 'cd7ea01363293552164286b8e8776a05e9291afab4884f7069fb2a5d19cf777e'
TOTAL, TARGETS, OLD_PRIMARY_COUNT = 4046, 248, 3336
LOCALES = ('ru', 'en')
OWNER5 = {'item_id', 'media_id', 'original_sha256', 'selection_fingerprint', 'publication_fingerprint'}
SHA_RE = re.compile(r'[0-9a-f]{64}')
SIGNED_RE = re.compile(r'(?:X-Amz-(?:Signature|Credential|Security-Token)|[?&](?:signature|sig|token|access_token|credential|grant)=)', re.I)


class Refused(RuntimeError):
    pass


def need(ok, label):
    if not ok:
        raise Refused(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def canonical_sha(value):
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode())


def uuid(value):
    need(isinstance(value, str) and str(UUID(value)) == value, 'Noncanonical UUID')
    return value


def digest(value):
    need(isinstance(value, str) and SHA_RE.fullmatch(value), 'Invalid SHA/fingerprint')
    return value


def local_path(value):
    p = Path(value)
    if p.is_absolute():
        return p.resolve()
    if p.parts and p.parts[0] == 'work':
        return (R / p).resolve()
    if p.parts and p.parts[0] == 'masters':
        return (W / 'archive' / p).resolve()
    return (W / p).resolve()


def pin(path, pins, expected=None):
    p = local_path(path)
    need(p.is_file(), 'Missing local input: ' + p.name)
    actual = sha(p.read_bytes())
    need(expected is None or actual == digest(expected), 'Pinned input changed: ' + p.name)
    need(str(p) not in pins or pins[str(p)] == actual, 'Input changed during local read: ' + p.name)
    pins[str(p)] = actual
    return p


def read(path, pins, expected=None):
    return json.loads(pin(path, pins, expected).read_bytes())


def row_list(value, label):
    result = value if isinstance(value, list) else value.get('rows') if isinstance(value, dict) else None
    need(isinstance(result, list) and all(isinstance(r, dict) for r in result), label + ': expected list or {rows:[...]}')
    return result


def without_image(row):
    return {k: v for k, v in row.items() if k != 'primary_image'}


def normalize_detail(row):
    result = dict(row)
    if result.get('primary_image'):
        result['primary_image'] = dict(result['primary_image'], width=960, height=640)
    return result


def assert_no_signed_urls(value):
    need(not SIGNED_RE.search(json.dumps(value, ensure_ascii=False)), 'Signed URL/grant found in serializable report/input')


def baseline_inputs(args):
    """All reads here are local; no API helper call is executed by import."""
    pins = {}
    pin(Path(__file__), pins)
    helper = pin(HELPER, pins, HELPER_SHA)
    spec = importlib.util.spec_from_file_location('fix248_reviewed_get', helper)
    h = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h)
    b = read(args.baseline, pins, BASELINE_SHA)
    manifest = read(W / 'archive/manifest.json', pins, MANIFEST_SHA)
    scope = manifest['replacements']
    byid = {uuid(r['item_id']): r for r in scope}
    need(len(scope) == len(byid) == TARGETS and len({r['n'] for r in scope}) == TARGETS, 'Exact 248 manifest scope')
    need(b['schema'] == 'FIXES248_ACTUAL_ANONYMOUS_BASELINE_V1' and b['status'] == 'CAPTURED_BINDINGS_CHECKED', 'Baseline schema/state')
    need(b['authentication_used'] is False and b['production_mutations'] == 0 and b['signed_URLs_persisted'] is False, 'Baseline anonymous provenance flags')
    assert_no_signed_urls(b)
    old = {}
    for loc in LOCALES:
        rows = b['global_census'][loc]
        old[loc] = {r['id']: r for r in rows}
        need(len(rows) == len(old[loc]) == TOTAL, 'Baseline 4046 UUID census: ' + loc)
        need(sum(bool(r['primary_image']) for r in rows) == OLD_PRIMARY_COUNT, 'Baseline 3336 primary count: ' + loc)
        need(set(byid) <= set(old[loc]), 'Target absent from baseline: ' + loc)
    need(set(old['ru']) == set(old['en']), 'Baseline RU/EN UUID set differs')
    detail_rows = b['target_detail_rows']
    details = {(r['item_id'], r['locale']): r for r in detail_rows}
    expected_pairs = {(u, l) for u in byid for l in LOCALES}
    need(len(detail_rows) == len(details) == 2 * TARGETS and set(details) == expected_pairs, 'Baseline 496 target details')
    gallery_rows = b['target_gallery_bodies']
    galleries = {r['item_id']: r for r in gallery_rows}
    need(len(gallery_rows) == len(galleries) == TARGETS and set(galleries) == set(byid), 'Baseline 248 gallery bodies')
    bindings = b['binding_checks']
    need(len(bindings) == TARGETS and {r['item_id'] for r in bindings} == set(byid) and all(r['eligible_binding_unchanged'] is True for r in bindings), 'Baseline eligible old bindings')
    endpoint_differences = []
    for u, m in byid.items():
        gallery = galleries[u]
        need(gallery['media_id'] == m['old_media_id'], 'Baseline old gallery media UUID')
        pin(gallery['path'], pins, gallery['sha256'])
        for loc in LOCALES:
            d = details[u, loc]
            p = d['projection']
            need(p['id'] == u and normalize_detail(p)['primary_image'] == old[loc][u]['primary_image'], 'Baseline gallery/detail primary mismatch')
            differences = [k for k in without_image(p) if p[k] != old[loc][u][k]]
            if differences:
                endpoint_differences.append({'item_id': u, 'locale': loc, 'different_fields': differences,
                    'comparison_policy': 'Each endpoint must remain exactly equal to its own pinned baseline.'})
            need(p['primary_image']['media_id'] == m['old_media_id'], 'Baseline old detail media UUID')
            need((p['primary_image']['width'], p['primary_image']['height']) == (1536, 1024), 'Baseline old detail size')
            if loc == 'ru':
                br = d['body']
                need(br and br['media_id'] == m['old_media_id'], 'Baseline actual RU old body missing')
                pin(br['path'], pins, br['sha256'])
    return dict(h=h, pins=pins, baseline=b, scope=byid, before=old,
                before_details=details, before_galleries=galleries,
                baseline_endpoint_differences=endpoint_differences)


def publication_inputs(args, x):
    pins, scope = x['pins'], x['scope']
    plan_doc = read(args.plan, pins, args.plan_sha)
    owner_doc = read(args.owner5, pins, args.owner5_sha)
    assert_no_signed_urls(plan_doc)
    assert_no_signed_urls(owner_doc)
    plan_rows, owner_rows = row_list(plan_doc, 'plan'), row_list(owner_doc, 'Owner5')
    planned, owners = {}, {}
    for row in plan_rows:
        u = uuid(row['item_id'])
        need(u in scope and u not in planned and row['n'] == scope[u]['n'], 'Plan duplicate/UUID/n scope')
        need('required_public_note' in row, 'Plan must explicitly specify required_public_note, including null')
        note = row['required_public_note']
        need(note is None or isinstance(note, str) and bool(note.strip()), 'Note must be exact literal nonempty string or null; bilingual UI note must be combined')
        master_value = row['master']['path'] if isinstance(row['master'], dict) else row['master']
        p = pin(master_value, pins, row['master_sha256'])
        with Image.open(p) as im:
            im.load()
            need(im.format == 'PNG' and im.size == (1536, 1024) and getattr(im, 'n_frames', 1) == 1, 'Selected original must be static 1536x1024 PNG')
            need(im.convert('RGBA').getchannel('A').getextrema() == (255, 255), 'Selected PNG must be opaque')
        planned[u] = {**row, 'master_path': str(p)}
    need(0 < len(planned) <= TARGETS, 'Plan must select between 1 and 248 actual replacements')
    for raw in owner_rows:
        row = raw.get('receipt', raw)
        need(isinstance(row, dict) and set(row) == OWNER5, 'Actual Owner5 receipt must contain exactly five literal fields')
        u = uuid(row['item_id'])
        need(u in planned and u not in owners, 'Owner5 duplicate/unplanned UUID')
        if 'receipt' in raw and 'n' in raw:
            need(type(raw['n']) is int and raw['n'] == planned[u]['n'], 'Owner5 wrapper n differs from planned item')
        uuid(row['media_id'])
        for key in OWNER5 - {'item_id', 'media_id'}:
            digest(row[key])
        need(row['original_sha256'] == planned[u]['master_sha256'], 'Actual Owner5 original SHA differs from planned PNG')
        need(row['media_id'] != scope[u]['old_media_id'], 'Replacement Owner5 still identifies old primary')
        owners[u] = row
    need(set(owners) == set(planned), 'Completed actual Owner5 coverage must equal the accepted plan')
    need(len({r['media_id'] for r in owners.values()}) == len(owners), 'Duplicate Owner5 media UUID across different target cards')
    holds = set(scope) - set(planned)
    if isinstance(plan_doc, dict) and 'hold_ids' in plan_doc:
        need(len(plan_doc['hold_ids']) == len(set(plan_doc['hold_ids'])) and set(plan_doc['hold_ids']) == holds, 'Declared HOLD partition differs')
    qa_count = None
    if args.qa_ledger:
        qa_doc = read(args.qa_ledger, pins, args.qa_ledger_sha)
        qa_rows = row_list(qa_doc, 'ROOT QA ledger')
        qa = {r['item_id']: r for r in qa_rows}
        need(len(qa_rows) == len(qa) and set(planned) <= set(qa), 'ROOT QA ledger coverage/duplicates')
        for u, r in planned.items():
            q = qa[u]
            need(q.get('status', q.get('decision')) in ('ACCEPT', 'ACCEPT_WITH_LIMITS'), 'Selected row not accepted in ROOT QA ledger')
            actual_sha = q.get('master_sha256') or q.get('master', {}).get('sha256') or q.get('actual_master', {}).get('sha256')
            need(actual_sha == r['master_sha256'], 'ROOT QA ledger master SHA differs from selected PNG')
        qa_count = len(qa)
    x.update(planned=planned, owners=owners, holds=holds, qa_row_count=qa_count)
    return x


def inspect_webp(raw, receipt, size, master=None, strict=True):
    """Actual decoded body, independently parsed RIFF, no saved URL or image bytes."""
    need(receipt['content_type'] == 'image/webp' and len(raw) >= 20 and raw[:4] == b'RIFF' and raw[8:12] == b'WEBP', 'Public WebP MIME/container')
    need(int.from_bytes(raw[4:8], 'little') + 8 == len(raw), 'WebP RIFF length')
    chunks, i, animation, metadata_flags = [], 12, False, False
    while i < len(raw):
        need(i + 8 <= len(raw), 'Truncated WebP chunk header')
        tag, n = raw[i:i + 4], int.from_bytes(raw[i + 4:i + 8], 'little')
        need(i + 8 + n + n % 2 <= len(raw), 'WebP chunk overrun/padding')
        chunks.append(tag.decode('ascii'))
        if tag == b'VP8X':
            need(n == 10, 'Invalid VP8X size')
            animation = bool(raw[i + 8] & 2)
            metadata_flags = bool(raw[i + 8] & 12)
        i += 8 + n + n % 2
    need(i == len(raw), 'WebP trailing bytes')
    if strict:
        need(sum(c in ('VP8 ', 'VP8L') for c in chunks) == 1 and chunks.count('VP8X') <= 1, 'WebP image chunk multiplicity')
        need(not animation and not metadata_flags and not (set(chunks) & {'ANIM', 'ANMF', 'EXIF', 'XMP '}), 'Published WebP must be static and contain no EXIF/XMP chunks/flags')
    with Image.open(BytesIO(raw)) as im:
        need(im.format == 'WEBP' and im.size == size and getattr(im, 'n_frames', 1) == 1, 'Public body dimensions/frame')
        im.load()
        need(im.convert('RGBA').getchannel('A').getextrema() == (255, 255), 'Public body opacity')
        clean_metadata = not metadata_flags and not (set(chunks) & {'EXIF', 'XMP '}) and not im.getexif() and not im.info.get('exif') and not im.info.get('xmp') and not im.info.get('XML:com.adobe.xmp')
        if strict:
            need(clean_metadata, 'Public decoded EXIF/XMP')
        result = {**receipt, 'dimensions': list(size), 'format': 'WEBP', 'opaque': True,
                  'single_frame': True, 'chunks': chunks, 'no_EXIF_XMP': bool(clean_metadata),
                  'strict_published_contract_applied': strict,
                  'raw_bytes_saved': False}
        if master:
            with Image.open(master) as src:
                expected = src.convert('RGB')
                if expected.size != size:
                    expected = expected.resize(size, Image.Resampling.LANCZOS)
            mae = sum(ImageStat.Stat(ImageChops.difference(im.convert('RGB'), expected)).mean) / 3
            need(mae <= 4.0, 'Published derivative MAE exceeds 4')
            result['MAE_RGB_0_255'] = round(mae, 6)
            result['master_sha256'] = sha(Path(master).read_bytes())
    return result


def body(x, url, u, loc, kind, recoveries, master=None, strict=True):
    raw, receipt = x['h'].fetch(url, 'FIX248 ' + kind + ' ' + u, loc, recoveries)
    result = inspect_webp(raw, receipt, (1536, 1024) if kind == 'detail' else (960, 640), master, strict)
    return {**result, 'item_id': u, 'locale': loc, 'kind': kind}


def published_image(image, owner, note, size):
    need(image and image['media_id'] == owner['media_id'], 'Published media differs from actual Owner5')
    need(image['media_type'] == 'image/webp' and (image['width'], image['height']) == size, 'Published MIME/dimensions')
    need(image['content_kind'] == 'prototype_illustration' and image['prototype_granularity'] == 'base_vehicle', 'Published public content kind/granularity')
    need(image['attribution_required'] is bool(note) and image['public_attribution'] == note, 'Exact required public note/attribution_required')


def verify(x, workers):
    h, before, selected = x['h'], x['before'], x['planned']
    receipts, recoveries, census, listed, raw_gallery = [], [], {}, {}, {}
    for loc in LOCALES:
        raw, rs = h.paged('/items', loc, recoveries)
        receipts.extend(rs)
        current = {r['id']: h.projection(r) for r in raw}
        need(len(raw) == len(current) == TOTAL and set(current) == set(before[loc]), 'Global 4046 UUID coverage: ' + loc)
        for u, old in before[loc].items():
            if u in selected:
                need(without_image(current[u]) == without_image(old), 'Published gallery card metadata/timestamps/aliases changed: ' + u + '/' + loc)
                published_image(current[u]['primary_image'], x['owners'][u], selected[u]['required_public_note'], (960, 640))
            else:
                need(current[u] == old, 'Unpublished global metadata/primary changed: ' + u + '/' + loc)
        need(sum(bool(r['primary_image']) for r in current.values()) == OLD_PRIMARY_COUNT, 'Global primary count changed: ' + loc)
        listed[loc], raw_gallery[loc] = current, {r['id']: r for r in raw}
        census[loc] = sorted(current.values(), key=lambda r: r['id'])
        print(json.dumps({'phase': 'GLOBAL_CENSUS_VERIFIED', 'locale': loc, 'total': TOTAL,
                          'published_metadata_unchanged': len(selected),
                          'unpublished_metadata_and_primary_unchanged': TOTAL - len(selected)}), flush=True)
    # Census URLs are deliberately neither persisted nor consumed after their grants age.
    raw_gallery.clear()

    def one_impl(pair):
        u, loc = pair
        raw, dr = h.get_json('/items/' + u, loc, None, recoveries)
        d = h.projection(raw)
        old_detail = x['before_details'][u, loc]['projection']
        is_published = u in selected
        need(without_image(d) == without_image(old_detail), 'Target DETAIL metadata/timestamps/aliases changed: ' + u + '/' + loc)
        need(normalize_detail(d)['primary_image'] == listed[loc][u]['primary_image'], 'Fresh target detail/census primary moved: ' + u + '/' + loc)
        if is_published:
            p = selected[u]
            published_image(d['primary_image'], x['owners'][u], p['required_public_note'], (1536, 1024))
            db = body(x, raw['primary_image']['url'], u, loc, 'detail', recoveries, p['master_path'])
        else:
            need(d == old_detail, 'HOLD/unpublished target primary changed: ' + u + '/' + loc)
            db = body(x, raw['primary_image']['url'], u, loc, 'detail', recoveries, strict=False)
            need(db['sha256'] == x['before_details'][u, 'ru']['body']['sha256'], 'HOLD original detail body changed: ' + u + '/' + loc)
        gallery, gr = h.get_json('/items', loc, {'manufacturer_id': d['manufacturer_id'], 'q': d['name'], 'page': 1, 'page_size': 100}, recoveries)
        exact = [r for r in gallery['items'] if r['id'] == u]
        need(len(exact) == 1 and h.projection(exact[0]) == listed[loc][u], 'Fresh gallery grant/projection moved: ' + u + '/' + loc)
        if is_published:
            published_image(h.projection(exact[0])['primary_image'], x['owners'][u], p['required_public_note'], (960, 640))
            gb = body(x, exact[0]['primary_image']['url'], u, loc, 'gallery', recoveries, p['master_path'])
        else:
            gb = body(x, exact[0]['primary_image']['url'], u, loc, 'gallery', recoveries, strict=False)
            need(gb['sha256'] == x['before_galleries'][u]['sha256'], 'HOLD original gallery body changed: ' + u + '/' + loc)
        return {'n': x['scope'][u]['n'], 'item_id': u, 'locale': loc, 'status': 'VERIFIED',
                'publication_state': 'PUBLISHED' if is_published else 'HOLD_UNPUBLISHED',
                'metadata_aliases_timestamps_exact': True, 'primary_binding_checked': True,
                'public_note_exact': True if is_published else None,
                'actual_Owner5': x['owners'].get(u), 'detail_projection': d,
                'image_bodies': {'detail': db, 'gallery': gb}}, [dr, gr]

    def one(pair):
        try:
            return one_impl(pair)
        except Exception as error:
            u, loc = pair
            safe_message = re.sub(r'https?://\S+', '[URL omitted]', str(error))
            return {'n': x['scope'][u]['n'], 'item_id': u, 'locale': loc, 'status': 'FAILED',
                    'failure': safe_message,
                    'publication_state': 'PUBLISHED' if u in selected else 'HOLD_UNPUBLISHED'}, []

    checks = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for check, rs in pool.map(one, [(u, loc) for u in sorted(x['scope']) for loc in LOCALES]):
            checks.append(check)
            receipts.extend(rs)
            if len(checks) % 40 == 0:
                print(json.dumps({'phase': 'ACTUAL_DETAIL_AND_GALLERY_BODIES_VERIFIED', 'locale_checks': len(checks), 'expected': 2 * TARGETS}), flush=True)
    checkmap = {(r['item_id'], r['locale']): r for r in checks}
    failures = [{k: r[k] for k in ('item_id', 'locale', 'failure')} for r in checks if r['status'] != 'VERIFIED']
    for u in x['scope']:
        pair = [checkmap[u, loc] for loc in LOCALES]
        if all(r['status'] == 'VERIFIED' for r in pair):
            if not all(pair[0]['image_bodies'][kind]['sha256'] == pair[1]['image_bodies'][kind]['sha256'] for kind in ('detail', 'gallery')):
                failures.append({'item_id': u, 'failure': 'RU/EN actual detail or gallery body SHA differs'})
    need(len(checks) == 2 * TARGETS, 'Actual target check coverage')
    if not failures:
        need(len(receipts) == 2 * 42 + 4 * TARGETS, 'Actual complete JSON GET count')
    bodies = [b for r in checks for b in r.get('image_bodies', {}).values()]
    ok = not failures
    return {'status': 'PASS_ANONYMOUS_READBACK' if ok else 'FAIL_ANONYMOUS_READBACK', 'HTTP_requested': True, 'HTTP_enabled': True,
            'finished_at_utc': now(), 'global_census': census,
            'global_census_summary': {loc: {'total': len(census[loc]), 'primary_count': OLD_PRIMARY_COUNT,
                'projection_sha256': canonical_sha(census[loc])} for loc in LOCALES},
            'target_detail_and_body_checks': checks, 'JSON_GET_receipts': receipts,
            'image_body_receipts': bodies, 'JSON_GET_count': len(receipts),
            'decoded_image_body_GET_count': len(bodies), 'transport_recoveries': recoveries,
            'verification_failures': failures, 'all_target_locale_checks_attempted': True,
            'GET_count_scope': 'Receipts from completed target checks; failed checks can have made additional GETs before refusal.',
            'maximum_published_MAE_RGB_0_255': max((b.get('MAE_RGB_0_255', 0) for b in bodies), default=0),
            'all_4046_metadata_and_all_unpublished_primaries_exact_RUEN': True,
            'all_248_target_DETAIL_metadata_exact_RUEN': ok,
            'published_actual_Owner5_media_and_original_SHA_bound_to_PNG': ok,
            'published_detail_gallery_static_opaque_no_EXIF_XMP_MAE_at_most_4': ok,
            'HOLD_unpublished_primary_and_actual_body_SHA_unchanged_RUEN': ok,
            'RUEN_detail_and_gallery_body_SHA_equal': ok}


def unchanged_pins(pins):
    for name, expected in pins.items():
        need(sha(Path(name).read_bytes()) == expected, 'Local input/code changed during verification: ' + Path(name).name)


def common_result(x):
    return {'schema': 'FIX248_FINAL_ANONYMOUS_VERIFICATION_V1', 'local_input_pins': x['pins'],
            'baseline_sha256': BASELINE_SHA, 'manifest_sha256': MANIFEST_SHA,
            'target_count': TARGETS, 'selected_count': len(x.get('planned', {})),
            'baseline_gallery_DETAIL_projection_differences': x['baseline_endpoint_differences'],
            'HOLD_unpublished_ids': sorted(x.get('holds', [])), 'ROOT_QA_ledger_rows': x.get('qa_row_count'),
            'expected_public_semantics': {'content_kind': 'prototype_illustration', 'prototype_granularity': 'base_vehicle'},
            'original_SHA_evidence_scope': 'Actual pinned Owner5 original_sha256 equals local selected PNG SHA; anonymous derivatives cannot independently expose original upload SHA or opaque fingerprints.',
            'subject_QA_scope': 'ROOT accepted publication plan; external PRO report is not an acceptance authority. This script checks readback and does not attest visual subject identity or generation dispatch.',
            'public_field_scope': 'Exact pinned anonymous projections only. Owner-only descriptions/order/editorial fields are not claimed verified by anonymous item DTO.',
            'authentication_or_cookies_used': False, 'signed_urls_persisted': False,
            'raw_body_bytes_persisted': False, 'production_mutations': 0,
            'generation_calls_by_this_script': 0, 'atomic_snapshot_claim': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check-baseline', action='store_true')
    mode.add_argument('--check-local', action='store_true')
    mode.add_argument('--run', action='store_true')
    parser.add_argument('--baseline', default=str(W / 'actual-before-public.json'))
    parser.add_argument('--plan', default=str(W / 'accepted-publication-plan.json'))
    parser.add_argument('--owner5', default=str(W / 'publication-owner5.json'))
    parser.add_argument('--plan-sha')
    parser.add_argument('--owner5-sha')
    parser.add_argument('--qa-ledger')
    parser.add_argument('--qa-ledger-sha')
    parser.add_argument('--workers', type=int, default=3, choices=range(1, 5))
    parser.add_argument('--output')
    args = parser.parse_args(argv)
    need(not args.run or NETWORK_REVIEWED_BY_ROOT, 'HTTP disabled: ROOT has not enabled the final run')
    need(not args.run or args.output, '--run requires a fresh exclusive output path')
    need(not args.run or args.plan_sha and args.owner5_sha, '--run requires frozen --plan-sha and --owner5-sha')
    need(not args.qa_ledger_sha or args.qa_ledger, '--qa-ledger-sha requires --qa-ledger')
    need(not args.run or not args.qa_ledger or args.qa_ledger_sha, 'Actual run requires pinned ROOT QA ledger SHA when supplied')
    out = local_path(args.output) if args.output else None
    need(out is None or not out.exists(), 'Refuse existing output overwrite')
    started = now()
    x = baseline_inputs(args)
    if args.check_baseline:
        result = {'status': 'BASELINE_LOCAL_VALIDATED_ONLY', 'HTTP_requested': False,
                  'HTTP_enabled': NETWORK_REVIEWED_BY_ROOT, 'global_counts': {l: TOTAL for l in LOCALES},
                  'baseline_target_details': 2 * TARGETS, 'baseline_local_body_files_pinned': 2 * TARGETS}
    else:
        publication_inputs(args, x)
        result = verify(x, args.workers) if args.run else {'status': 'LOCAL_INPUTS_VALIDATED_ONLY', 'HTTP_requested': False,
                                                           'HTTP_enabled': NETWORK_REVIEWED_BY_ROOT}
    unchanged_pins(x['pins'])
    result.update(common_result(x), started_at_utc=started, completed_at_utc=now())
    assert_no_signed_urls(result)
    if out:
        unchanged_pins(x['pins'])
        with out.open('x') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
            f.write('\n')
    print(json.dumps({'status': result['status'], 'selected_count': result['selected_count'],
                      'HOLD_count': len(result['HOLD_unpublished_ids']), 'local_input_pins': len(x['pins']),
                      'HTTP_requested': result['HTTP_requested'], 'output_sha256': sha(out.read_bytes()) if out else None}), flush=True)
    return result


if __name__ == '__main__':
    try:
        if main().get('status') == 'FAIL_ANONYMOUS_READBACK':
            raise SystemExit(2)
    except Exception as error:
        # Never dump raw DTOs, response objects, URLs or signed grants on failure.
        message = str(error)
        message = re.sub(r'https?://\S+', '[URL omitted]', message)
        print('VERIFICATION_REFUSED: ' + message, file=sys.stderr)
        raise SystemExit(1) from None
