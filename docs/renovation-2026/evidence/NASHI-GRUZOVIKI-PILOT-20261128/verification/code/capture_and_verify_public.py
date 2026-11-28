#!/usr/bin/env python3
"""NG GET-only adapter. Unbound by default; no HTTP at import or without root binding.

Pure local input checking and capture are separate. The root-reviewed external
binding pins the frozen ledger, scripts and offline/local receipts without a
ledger/code/hash cycle. Ordinary offline tests use an explicit memory transport.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

W = Path(__file__).resolve().parent
MANDATORY = {
    'preflight-public-catalogue.json', 'manufacturer-plan.json', 'sealed-final-fields.json',
    'root-final-source-disposition.json', 'owner-final-readback.json',
    'approved-existing-image-plan.json', 'root-media-visual-adoptions.json',
    'existing-native-source-trace-final.json', 'own-logos-and-names-preflight.json',
    'logo-actual-owner-activation.json', 'logo-actual-public-ru-en.json',
    'verify_public_result.py', 'capture_and_verify_public.py', 'test_final_guards_offline.py',
    'input-integrity.json', 'structural-validation.json',
    'source45-finite-factual-review.json', 'existing-media-audit-final.json',
    'root-provisional-four-media-physical-adoptions.json',
}
sha = lambda raw: hashlib.sha256(raw).hexdigest()
now = lambda: datetime.now(timezone.utc).isoformat()


def read(work, name):
    return json.loads((work / name).read_text(encoding='utf-8'))


def load_framework(work):
    spec = importlib.util.spec_from_file_location('ng_pure_guards', work / 'verify_public_result.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def safe_path(work, name):
    p = Path(name)
    assert isinstance(name, str) and not p.is_absolute() and '..' not in p.parts
    assert p.parts and p.parts[0] not in {'.', ''}
    result = work / p
    assert result.resolve().is_relative_to(work.resolve()), 'Input path escapes work directory'
    return result


def check_pins(work, pins):
    assert isinstance(pins, dict) and MANDATORY <= pins.keys(), 'Frozen mandatory input pins missing'
    for name, expected_sha in pins.items():
        assert len(expected_sha) == 64 and sha(safe_path(work, name).read_bytes()) == expected_sha, ('Input changed', name)


def factual_source_pins(work, source, v):
    rows = source['rows']
    assert len(rows) == 45 and {r['source_record_id'] for r in rows} == v.SOURCE_IDS
    assert all(r['recommendation'] == 'CREATE' and r['card_candidate_ids'] == [r['source_record_id']] for r in rows)
    facts = {}
    for row in rows:
        evidence = row['current_factual_evidence']
        assert evidence['individual_product_url'].startswith('https://')
        assert evidence['actual_scale_metadata'] == '1:43'
        html_path, html_sha = evidence['source_html_path'], evidence['source_html_sha256']
        facts[html_path] = html_sha
        photos = evidence['selected_factual_photos']
        assert photos and any(p['visual_classification'] == 'ACTUAL_MINIATURE_PHOTOGRAPH' for p in photos)
        for photo in photos:
            assert photo['source_pixels_factual_only'] is True and photo['new_generation_allowed'] is False
            assert photo['visual_classification'] in {
                'ACTUAL_MINIATURE_PHOTOGRAPH', 'BRANDED_PACKAGED_MINIATURE_PHOTOGRAPH',
                'ACTUAL_MINIATURE_UNDERSIDE_PHOTOGRAPH',
            }, 'Unreviewed/full-size/placeholder source image cannot prove a card'
            name, digest = photo['path'], photo['sha256']
            assert name not in facts or facts[name] == digest
            facts[name] = digest
    for name, digest in facts.items():
        assert sha(safe_path(work, name).read_bytes()) == digest, ('Factual source changed', name)
    return facts


def load_local_inputs(work, v, *, mock_only=False):
    """All checks are local. No transport helper or API is called here."""
    work = Path(work)
    frozen_name = 'ledger-for-final-verification.json'
    ledger_raw = (work / frozen_name).read_bytes()
    ledger = json.loads(ledger_raw)
    if mock_only:
        assert ledger.get('fixture_kind') == 'SYNTHETIC_NOT_ACTUAL_PUBLICATION'
    else:
        assert not ledger.get('fixture_kind'), 'Mock input cannot become actual proof'
    pins = ledger['final_verification_inputs']
    check_pins(work, pins)
    intake = read(work, 'input-integrity.json')
    original_names = {'research-input/' + r['path'] for r in intake['members']}
    assert len(original_names) == len(intake['members']) == 20
    assert all(n.startswith('research-input/NASHI_GRUZOVIKI_OMA_VERSTAS_RESEARCH_2026-11-20/') for n in original_names)
    assert original_names <= pins.keys()
    assert all(pins['research-input/' + r['path']] == r['sha256'] for r in intake['members'])
    baseline_raw = (work / 'preflight-public-catalogue.json').read_bytes()
    baseline = json.loads(baseline_raw)
    baseline_sha = sha(baseline_raw)
    assert baseline_sha != v.PROVISIONAL_BASELINE_SHA256, 'Provisional pre-ICV baseline is forbidden'
    assert baseline['total'] == len(baseline['items']) == len(baseline['items_ru'])
    assert baseline['primary_media_reference_count'] == sum(r['primary_image'] is not None for r in baseline['items'])
    assert len({r['id'] for r in baseline['items']}) == len(baseline['items'])
    assert {r['id'] for r in baseline['items_ru']} == {r['id'] for r in baseline['items']}
    assert baseline['target_public_candidates'] == []
    maker = ledger['manufacturer']['id']
    assert all(r['manufacturer_id'] != maker for r in baseline['items'])
    assert maker not in {r['id'] for r in baseline['generic_manufacturer_listing']}
    assert maker not in {r['manufacturer']['id'] for r in baseline['manufacturer_details_ru_en']}
    # Runtime identity, not a source-code constant. The actual HTTP entrypoint
    # additionally requires configure_actual_binding + final_input_gate.
    v.MAKER, v.BASELINE_SHA256 = maker, baseline_sha
    sealed = read(work, 'sealed-final-fields.json')
    source = read(work, 'root-final-source-disposition.json')
    expected = v.source_scope({'status': sealed['status'], 'rows': sealed['items']},
        {**source, 'hold_source_ids': source['no_new_card_source_ids']}, baseline)
    mapping = v.actual_card_scope(ledger, expected)
    owner_sha = v.owner_scope(read(work, 'owner-final-readback.json'), expected, mapping)
    approved = read(work, 'approved-existing-image-plan.json')['rows']
    adoptions = read(work, 'root-media-visual-adoptions.json')['adoptions']
    gaps = v.media_scope(approved, ledger['media'], mapping, baseline, adoptions)
    trace = read(work, 'existing-native-source-trace-final.json')['rows']
    v.native_original_scope(approved, trace)
    physical = read(work, 'root-provisional-four-media-physical-adoptions.json')['adoptions']
    for p in approved:
        adopted = physical[p['candidate_id']]
        assert adopted['accepted_physical_pair'] is True and adopted['root_FULL_native_and_target_viewed'] is True
        assert all(adopted[k] == p[k] for k in ('source_item_id', 'source_media_id', 'source_original_sha256'))
    actual_fact_pins = factual_source_pins(work, read(work, 'source45-finite-factual-review.json'), v)
    audit = read(work, 'existing-media-audit-final.json')
    assert audit['approved_candidate_ids'] == sorted(p['candidate_id'] for p in approved)
    assert audit['gap_candidate_ids'] == sorted(gaps)
    assert audit['generation_calls'] == 0
    meta = read(work, 'manufacturer-plan.json')
    for locale in ('ru', 'en'):
        assert isinstance(meta['display_name_' + locale], str) and meta['display_name_' + locale]
        assert isinstance(meta['description_' + locale], str) and meta['description_' + locale]
    logo_doc = read(work, 'own-logos-and-names-preflight.json')
    assert logo_doc['selected_shared_source'] == 'ru'
    logo = next(r for r in logo_doc['source_assets'] if r['locale_file'] == 'ru')
    assert sha(Path(logo['source_file']).read_bytes()) == logo['source_sha256']
    logo_owner = read(work, 'logo-actual-owner-activation.json')
    assert logo_owner['state'] == 'succeeded' and logo_owner['actual_owner_original_sha_verified'] is True
    assert logo_owner['target_id'] == maker and logo_owner['target_kind'] == 'manufacturer'
    assert logo_owner['actual_owner_original_sha256'] == logo['source_sha256']
    assert logo_owner['operation_id'] == ledger['logo']['operation_id'] and logo_owner['logo_id'] == ledger['logo']['logo_id']
    assert logo_owner['history_version_count'] == logo_owner['filechooser_setFiles_calls'] == logo_owner['save_activate_clicks'] == 1
    return dict(work=work, v=v, ledger=ledger, snapshot_name=frozen_name, snapshot_sha=sha(ledger_raw),
        pins=pins, baseline=baseline, baseline_sha=baseline_sha, expected=expected, mapping=mapping,
        owner_sha=owner_sha, approved=approved, adoptions=adoptions, gaps=gaps, meta=meta, logo=logo,
        factual_pins=actual_fact_pins, framework_sha=sha((work / 'verify_public_result.py').read_bytes()),
        adapter_sha=sha((work / 'capture_and_verify_public.py').read_bytes()), mock_only=mock_only)


def unchanged_local_inputs(ctx):
    work, v = ctx['work'], ctx['v']
    assert sha((work / ctx['snapshot_name']).read_bytes()) == ctx['snapshot_sha'], 'Frozen ledger changed'
    check_pins(work, ctx['pins'])
    for name, digest in ctx['factual_pins'].items():
        assert sha(safe_path(work, name).read_bytes()) == digest, ('Factual input changed', name)
    assert sha((work / 'capture_and_verify_public.py').read_bytes()) == ctx['adapter_sha']
    v.native_original_scope(ctx['approved'], read(work, 'existing-native-source-trace-final.json')['rows'])
    assert sha(Path(ctx['logo']['source_file']).read_bytes()) == ctx['logo']['source_sha256']


def bind_actual_capture(ctx, binding_sha256):
    """External binding pins receipts after offline checks; no circular hash pins."""
    v, work = ctx['v'], ctx['work']
    path = work / 'final-actual-input-binding.json'
    raw = path.read_bytes()
    assert sha(raw) == binding_sha256, 'Explicit root-reviewed binding SHA differs'
    binding = json.loads(raw)
    assert binding['baseline_sha256'] == ctx['baseline_sha']
    assert binding['manufacturer_id'] == ctx['ledger']['manufacturer']['id']
    assert binding['frozen_ledger_sha256'] == ctx['snapshot_sha']
    assert binding['framework_sha256'] == ctx['framework_sha']
    assert binding['verification_code_sha256'] == ctx['adapter_sha']
    receipt_names = {'verifier-offline-guards.json', 'final-local-inputs-verification.json'}
    assert set(binding['local_receipt_sha256']) == receipt_names
    for name, expected_sha in binding['local_receipt_sha256'].items():
        assert sha((work / name).read_bytes()) == expected_sha
    guards = read(work, 'verifier-offline-guards.json')
    assert guards['status'] == 'PASS' and guards['final_actual_inputs_bound'] is True
    assert guards['tests_passed'] == len(guards['tests']) > 0 and all(r['status'].startswith('PASS') for r in guards['tests'])
    assert guards['http_requests'] == guards['production_mutations'] == 0
    assert guards['mock_media_counts_covered'] == [0, 1, 2, 3, 4]
    for name in ('verify_public_result.py', 'capture_and_verify_public.py', 'test_final_guards_offline.py'):
        assert guards['input_sha256'].get(name) == ctx['pins'][name], 'Stale offline guard code pin'
    local = read(work, 'final-local-inputs-verification.json')
    assert local['status'] == 'PASS_ACTUAL_FROZEN_INPUTS_NO_NETWORK'
    assert local['http_requests'] == local['production_mutations'] == 0
    assert local['owner19_projection_sha256'] == ctx['owner_sha']
    assert local['actual_new_target_UUIDs'] == len(ctx['mapping']) == 45
    assert local['actual_published_media_bindings'] == len(ctx['approved'])
    assert local['distinct_native_originals'] == len({p['source_original_sha256'] for p in ctx['approved']})
    required_local = {**ctx['pins'], ctx['snapshot_name']: ctx['snapshot_sha']}
    assert all(local['input_sha256'].get(name) == pin for name, pin in required_local.items())
    v.configure_actual_binding(binding, binding_sha256)
    v.final_input_gate()
    ctx['binding_sha'] = binding_sha256
    ctx['receipt_pins'] = binding['local_receipt_sha256']
    return binding


def capture_scope(ctx, h, *, mock_only=False):
    """GET capture against reviewed helper, or explicit in-memory offline transport."""
    v, work = ctx['v'], ctx['work']
    if mock_only:
        assert ctx['mock_only'] is True and h.is_mock_transport is True
    else:
        assert ctx['mock_only'] is False
        v.final_input_gate()
        assert ctx.get('binding_sha') == v.FINAL_BINDING_SHA256
    unchanged_local_inputs(ctx)
    b, expected, mapping, ledger = (ctx[k] for k in ('baseline', 'expected', 'mapping', 'ledger'))
    maker = ledger['manufacturer']['id']
    inverse = {uid: c for c, uid in mapping.items()}
    media, gaps = ledger['media'], ctx['gaps']
    started, receipts, census, makers, logos, details = now(), [], {}, [], [], []
    once, recoveries = h.get_json, []
    def resilient(path, *, locale='en', params=None):
        for attempt in range(1, 4):
            try:
                return once(path, locale=locale, params=params)
            except h.VerificationFailure as error:
                if 'transport failure (URL omitted)' not in str(error) or attempt == 3:
                    raise
                recoveries.append({'path': path, 'locale': locale, 'failed_attempt': attempt})
    h.get_json = resilient
    try:
        for locale, key in [('en', 'items'), ('ru', 'items_ru')]:
            raw, rs = h.paged('/items', locale=locale)
            receipts += rs
            rows = sorted(map(h.item_projection, raw), key=lambda r: r['id'])
            v.preserve_old_items(b, rows, inverse, locale)
            assert len(rows) == len(b['items']) + 45
            assert sum(r['primary_image'] is not None for r in rows) == b['primary_media_reference_count'] + len(media)
            for row in rows:
                if row['id'] not in inverse:
                    continue
                c = inverse[row['id']]
                f = expected[c]
                assert row['name'] == f['display_name_' + locale] and row['manufacturer_id'] == maker
                assert row['manufacturer_name'] == ctx['meta']['display_name_' + locale]
                assert row['series'] is None and row['scale']['id'] == f['scale_id']
                assert (row['brand']['id'] if row['brand'] else None) == f['brand_id']
                for k in ('article_number', 'issue_number', 'prototype_model', 'colour_name', 'prototype_production_years', 'release_date', 'aliases'):
                    assert row[k] == f[k], (c, k)
                assert row['merged_into_id'] is None and row['merged_at'] is None
                image = row['primary_image']
                if c in gaps:
                    assert image is None
                else:
                    assert image['media_id'] == media[c]['media_id']
                    assert [image['width'], image['height']] == [960, 640]
                    assert image['content_kind'] == 'prototype_illustration' and image['prototype_granularity'] == 'base_vehicle'
            census[key] = rows
            series, rs = h.paged('/series', locale=locale)
            receipts += rs
            v.preserve_old_series(b['series_' + locale], series)
            census['series_' + locale] = sorted(map(v.series_projection, series), key=lambda r: r['id'])
        for path, key in [('/brands', 'brands'), ('/scales', 'scales')]:
            rows, rs = h.paged(path)
            receipts += rs
            assert sorted(rows, key=lambda r: r['id']) == sorted(b[key], key=lambda r: r['id'])
        generic, rs = h.paged('/manufacturers')
        receipts += rs
        v.generic_maker_scope(b, generic)
        old = {(r['locale'], r['manufacturer']['id']): r for r in b['manufacturer_details_ru_en']}
        old_ids = {uid for _, uid in old}
        assert len(old) == 2 * len(old_ids) and all((loc, uid) in old for loc in ('ru', 'en') for uid in old_ids)
        def maker_read(pair):
            locale, uid = pair
            d, receipt = h.get_json('/manufacturers/' + uid, locale=locale)
            p = h.maker_projection(d['manufacturer'])
            body = None
            if uid == maker:
                assert d['item_count'] == 45 and d['series'] == [] and p['public_logo_present']
                assert p['name'] == p['display_name'] == ctx['meta']['display_name_' + locale]
                assert p['description'] == ctx['meta']['description_' + locale]
                body = h.inspect_image(d['manufacturer']['logo_url'], label='NG own logo ' + locale,
                    expected_dimensions=ctx['logo']['expected_logo_dimensions'], require_transparency=True)
                assert body['sha256'] == ctx['logo']['expected_logo_sha256'] and body['bytes'] == ctx['logo']['expected_logo_byte_size']
            else:
                before = old[(locale, uid)]
                assert p == before['manufacturer'] and d['item_count'] == before['item_count']
                wanted = {r['id'] for r in b['series_' + locale] if r['manufacturer_id'] == uid}
                current = [r['id'] for r in d['series']]
                assert len(current) == len(set(current)) and set(current) == wanted
            return {'locale': locale, 'manufacturer_id': uid, 'public_projection': p, 'item_count': d['item_count']}, receipt, body
        with ThreadPoolExecutor(max_workers=4) as pool:
            for detail, receipt, body in pool.map(maker_read, [(loc, uid) for uid in sorted(old_ids | {maker}) for loc in ('en', 'ru')]):
                makers.append(detail)
                receipts.append(receipt)
                if body:
                    logos.append({'locale': detail['locale'], 'body': body})
        listed = {(loc, r['id']): r for loc, key in [('en', 'items'), ('ru', 'items_ru')] for r in census[key]}
        def card_read(pair):
            locale, uid = pair
            d, receipt = h.get_json('/items/' + uid, locale=locale)
            c = inverse[uid]
            projected, before = h.item_projection(d), listed[(locale, uid)]
            bodies = None
            if c in gaps:
                assert d['primary_image'] is None and projected == before
            else:
                projected['primary_image']['width'] = before['primary_image']['width']
                projected['primary_image']['height'] = before['primary_image']['height']
                assert projected == before
                assert [d['primary_image']['width'], d['primary_image']['height']] == [1536, 1024]
                fresh, rs = h.paged('/items', locale=locale,
                    params={'manufacturer_id': maker, 'q': expected[c]['display_name_' + locale]})
                exact = [r for r in fresh if r['id'] == uid]
                assert len(exact) == 1
                image = exact[0]['primary_image']
                assert image['media_id'] == media[c]['media_id']
                assert [image['width'], image['height']] == [960, 640]
                assert image['content_kind'] == 'prototype_illustration' and image['prototype_granularity'] == 'base_vehicle'
                gallery = h.inspect_image(image['url'], label='NG gallery ' + uid + ' ' + locale, expected_dimensions=[960, 640])
                detail = h.inspect_image(d['primary_image']['url'], label='NG detail ' + uid + ' ' + locale, expected_dimensions=[1536, 1024])
                bodies = {'gallery': gallery, 'detail': detail, 'grant_refresh_receipts': rs}
            return {'locale': locale, 'candidate_id': c, 'item_id': uid, 'image_bodies': bodies}, receipt
        with ThreadPoolExecutor(max_workers=4) as pool:
            for detail, receipt in pool.map(card_read, [(loc, uid) for uid in sorted(inverse) for loc in ('en', 'ru')]):
                details.append(detail)
                receipts.append(receipt)
                if detail['image_bodies']:
                    receipts += detail['image_bodies']['grant_refresh_receipts']
    finally:
        h.get_json = once
    unchanged_local_inputs(ctx)
    extra_pins = {}
    if not mock_only:
        assert sha((work / 'final-actual-input-binding.json').read_bytes()) == ctx['binding_sha']
        for name, digest in ctx['receipt_pins'].items():
            assert sha((work / name).read_bytes()) == digest
        extra_pins = {**ctx['receipt_pins'], 'final-actual-input-binding.json': ctx['binding_sha']}
    result = {
        'schema': 'NG_FINAL_ANONYMOUS_SCOPE_V1',
        'status': 'PASS_PUBLIC_SCOPE_MOCK_ONLY' if mock_only else 'PASS_PUBLIC_SCOPE',
        'started_at_utc': started, 'completed_at_utc': now(),
        'new_item_count': 45, 'verified_published_items': 45,
        'new_primary_media_count': len(media), 'new_illustrated_items': len(media),
        'distinct_native_originals': len({p['source_original_sha256'] for p in ctx['approved']}),
        'new_unillustrated_items': len(gaps), 'generation_calls': 0,
        'remaining_image_gap_candidate_ids': sorted(gaps), 'global_public_census': census,
        'maker_checks': makers, 'logo_checks': logos, 'detail_checks': details,
        'request_receipts': receipts, 'transient_transport_recoveries': recoveries,
        'input_sha256': {**ctx['pins'], ctx['snapshot_name']: ctx['snapshot_sha'], **extra_pins},
        'owner19_projection_sha256': ctx['owner_sha'], 'verification_code_sha256': ctx['adapter_sha'],
        'framework_sha256': ctx['framework_sha'], 'ledger_sha256_at_capture': ctx['snapshot_sha'],
        'old_item_count_preserved_RU_EN': len(b['items']), 'old_known_maker_count_preserved_RU_EN': len(old_ids),
        'old_series_count_preserved_RU_EN': len(b['series_en']),
        'cookies_or_authorization_used': False, 'signed_urls_persisted': False,
        'production_mutations': False, 'is_atomic_database_snapshot': False,
        'mock_transport_only': mock_only,
    }
    return result


def main():
    args = argparse.ArgumentParser()
    args.add_argument('--binding-sha256', required=True)
    options = args.parse_args()
    output = W / 'final-public-verification-actual.json'
    assert not output.exists(), 'Never overwrite an actual public capture'
    v = load_framework(W)
    v.require(v.FINAL_INPUTS_BOUND is True and v.FINAL_CAPTURE_IMPLEMENTED is True,
        'Root has not reviewed/bound final NG inputs; no HTTP permitted')
    ctx = load_local_inputs(W, v)
    bind_actual_capture(ctx, options.binding_sha256)
    h = v.reviewed_public_helpers()
    result = capture_scope(ctx, h)
    with output.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'status': result['status'], 'new_items': 45,
        'new_images': result['new_primary_media_count'], 'gaps': result['new_unillustrated_items'],
        'sha256': sha(output.read_bytes())}))


if __name__ == '__main__':
    main()
