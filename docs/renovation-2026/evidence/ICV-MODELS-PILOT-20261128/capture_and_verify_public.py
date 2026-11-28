"""ICV anonymous final capture. UNBOUND; root must review and enable the HTTP gate.

local_inputs() performs no HTTP. All actual bindings come from the root-pinned
final-verification-binding.json and frozen ledger, never from source-code guesses.
"""
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import csv, hashlib, importlib.util, json, re

W = Path(__file__).resolve().parent
FINAL_HTTP_REVIEWED = True
sha = lambda raw: hashlib.sha256(raw).hexdigest()
now = lambda: datetime.now(timezone.utc).isoformat()
MANDATORY = {'final-verification-binding.json', 'preflight-public-catalogue.json', 'manufacturer-plan.json',
             'sealed-final-fields.json', 'root-final-source-disposition.json', 'owner-final-readback.json',
             'approved-existing-image-plan.json', 'root-media-visual-adoptions.json',
             'existing-native-source-trace-final.json', 'own-logos-and-names-preflight.json',
             'logo-actual-owner-activation.json', 'logo-actual-public-ru-en.json',
             'verify_public_result.py', 'capture_and_verify_public.py', 'input-integrity.json',
             'structural-validation.json', 'source134-finite-factual-review-proposal.json'}

def read(name):
    return json.loads((W / name).read_text())

def safe_input(name):
    return isinstance(name, str) and not Path(name).is_absolute() and '..' not in Path(name).parts

def local_inputs(ledger_name='production-mutation-ledger.json'):
    """Validate actual root-frozen evidence only; no request/import side effects."""
    code_sha = sha(Path(__file__).read_bytes())
    ledger_sha = sha((W / ledger_name).read_bytes())
    ledger = read(ledger_name)
    assert ledger['status'] == 'ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION'
    assert ledger['publication_scope_sealed'] is True
    pins = ledger['final_verification_inputs']
    assert MANDATORY <= set(pins) and all(safe_input(n) for n in pins)
    for name, digest in pins.items():
        assert sha((W / name).read_bytes()) == digest, ('Input changed', name)
    cfg = read('final-verification-binding.json')
    assert cfg['schema'] == 'ICV_ROOT_FINAL_VERIFICATION_BINDING_V1'
    assert re.fullmatch(r'[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}', cfg['manufacturer_id'])
    assert cfg['capture_adapter_sha256'] == code_sha
    framework = W / 'verify_public_result.py'
    assert cfg['framework_sha256'] == sha(framework.read_bytes()) == pins['verify_public_result.py']
    spec = importlib.util.spec_from_file_location('icv_pure_final_guards', framework)
    v = importlib.util.module_from_spec(spec); spec.loader.exec_module(v)
    assert v.MAKER == cfg['manufacturer_id']
    baseline = read('preflight-public-catalogue.json')
    assert sha((W/'preflight-public-catalogue.json').read_bytes()) == cfg['baseline_sha256'] == v.BASELINE_SHA256
    assert len(baseline['items']) == len(baseline['items_ru']) == baseline['total']
    assert len({r['id'] for r in baseline['items']}) == baseline['total']
    assert sum(r['primary_image'] is not None for r in baseline['items']) == baseline['primary_media_reference_count']
    assert v.MAKER not in {r['manufacturer']['id'] for r in baseline['manufacturer_details_ru_en']}
    intake = read('input-integrity.json')
    assert intake['source_validator_executed'] is False and len(intake['members']) == 21
    originals = {'research-input/' + r['path']: r['sha256'] for r in intake['members']}
    assert len(originals) == 21 and all(n.startswith('research-input/ICV_MODELS_OMA_VERSTAS_RESEARCH_2026-11-22/') for n in originals)
    assert all(pins.get(n) == digest for n, digest in originals.items())
    plan = read('sealed-final-fields.json'); disposition = read('root-final-source-disposition.json')
    held = disposition.get('hold_source_ids', disposition.get('no_new_card_source_ids'))
    expected = v.source_scope({'status': plan['status'], 'rows': plan['items']},
                              {**disposition, 'hold_source_ids': held}, baseline)
    # Root may narrow recommendations. Every active card must still derive from
    # an immutable field proposal, plus explicitly documented root-only deltas.
    proposal_name = cfg['field_proposal_path']
    assert proposal_name in pins
    proposed = {r['candidate_id']: dict(r['catalogue_fields']) for r in read(proposal_name)['items']}
    assert set(expected) <= set(proposed)
    for fields in proposed.values(): fields['manufacturer_id'] = v.MAKER
    touched = set()
    for change in cfg['root_field_amendments']:
        key = change['candidate_id'], change['field']
        assert key not in touched and key[0] in expected and key[1] in v.OWNER_FIELDS
        assert key[1] != 'manufacturer_id' and proposed[key[0]][key[1]] == change['old_value']
        proposed[key[0]][key[1]] = change['new_value']; touched.add(key)
    assert all(fields == proposed[c] for c, fields in expected.items())
    factual = read('source134-finite-factual-review-proposal.json')
    assert disposition['source_review_sha256'] == pins['source134-finite-factual-review-proposal.json']
    factual_by_id = {r['candidate_id']: r for r in factual['rows']}
    assert len(factual['rows']) == len(factual_by_id) == 134 and set(factual_by_id) == v.SOURCE_IDS
    original_candidates = list(csv.DictReader((W/'research-input/ICV_MODELS_OMA_VERSTAS_RESEARCH_2026-11-22/icv_candidates.csv').open(encoding='utf-8-sig')))
    assert all(factual_by_id[r['candidate_id']]['raw_source_record_unchanged'] == r for r in original_candidates)
    for source_id, targets in disposition['source_to_cards'].items():
        if targets:
            evidence = factual_by_id[source_id]['current_evidence']
            assert evidence and evidence['selected_factual_photos']
            assert all(p['visual_classification'] == 'ACTUAL_MINIATURE_PHOTOGRAPH' for p in evidence['selected_factual_photos'])
    mapping = v.actual_card_scope(ledger, expected)
    owner_sha = v.owner_scope(read('owner-final-readback.json'), expected, mapping)
    approved = read('approved-existing-image-plan.json')['rows']
    adoptions = read('root-media-visual-adoptions.json')['adoptions']
    gaps = v.media_scope(approved, ledger['media'], mapping, baseline, adoptions)
    v.native_original_scope(approved, read('existing-native-source-trace-final.json')['rows'])
    receipt_scope = []
    for receipt in cfg['media_receipts']:
        assert receipt['path'] in pins and receipt['candidate_ids']
        receipt_scope += receipt['candidate_ids']
    assert len(receipt_scope) == len(set(receipt_scope)) and set(receipt_scope) == {r['candidate_id'] for r in approved}
    actual_counts = {'cards': len(mapping), 'media_bindings': len(approved),
                     'unique_originals': len({r['source_original_sha256'] for r in approved}), 'gaps': len(gaps)}
    assert cfg['expected_counts'] == actual_counts
    meta = read('manufacturer-plan.json')
    logo = next(r for r in read('own-logos-and-names-preflight.json')['source_assets'] if r['locale_file'] == 'ru')
    logo_owner = read('logo-actual-owner-activation.json')
    assert logo_owner['state'] == 'succeeded' and logo_owner['actual_owner_original_sha_verified'] is True
    assert logo_owner['target_id'] == v.MAKER and logo_owner['target_kind'] == 'manufacturer'
    assert logo_owner['actual_owner_original_sha256'] == logo['source_sha256']
    assert logo_owner['operation_id'] == ledger['logo']['operation_id'] and logo_owner['logo_id'] == ledger['logo']['logo_id']
    assert logo_owner['history_version_count'] == logo_owner['filechooser_setFiles_calls'] == logo_owner['save_activate_clicks'] == 1
    return locals()

def main():
    assert FINAL_HTTP_REVIEWED is True, 'Unbound/unreviewed ICV capture; no HTTP permitted'
    output = W / 'final-public-verification-actual.json'
    assert not output.exists(), 'Do not overwrite an actual capture'
    x = local_inputs()
    v, baseline, expected, mapping = (x[k] for k in ('v', 'baseline', 'expected', 'mapping'))
    ledger, pins, approved, gaps, meta, logo = (x[k] for k in ('ledger', 'pins', 'approved', 'gaps', 'meta', 'logo'))
    maker = v.MAKER; inverse = {uid: c for c, uid in mapping.items()}; media = {r['candidate_id']: r for r in approved}
    h = v.reviewed_public_helpers(); once = h.get_json; recoveries = []
    def resilient(path, *, locale='en', params=None):
        for attempt in range(1, 4):
            try: return once(path, locale=locale, params=params)
            except h.VerificationFailure as error:
                if 'transport failure (URL omitted)' not in str(error) or attempt == 3: raise
                recoveries.append({'path': path, 'locale': locale, 'failed_attempt': attempt})
    h.get_json = resilient
    started = now(); receipts = []; census = {}; maker_checks = []; logo_checks = []; detail_checks = []
    for locale, key in [('en', 'items'), ('ru', 'items_ru')]:
        raw, rs = h.paged('/items', locale=locale); receipts += rs
        rows = sorted(map(h.item_projection, raw), key=lambda r: r['id'])
        v.preserve_old_items(baseline, rows, set(inverse), locale)
        assert len(rows) == len(baseline['items']) + len(mapping)
        assert sum(r['primary_image'] is not None for r in rows) == baseline['primary_media_reference_count'] + len(media)
        for row in rows:
            if row['id'] not in inverse: continue
            c = inverse[row['id']]; f = expected[c]
            assert row['name'] == f['display_name_' + locale] and row['manufacturer_id'] == maker
            assert row['series'] is None and row['scale']['id'] == f['scale_id']
            assert (row['brand']['id'] if row['brand'] else None) == f['brand_id']
            for k in ('article_number', 'issue_number', 'prototype_model', 'colour_name', 'prototype_production_years', 'release_date', 'aliases'):
                assert row[k] == f[k], (c, k)
            assert row['merged_into_id'] is None
            image = row['primary_image']
            if c in gaps: assert image is None
            else:
                assert image['media_id'] == ledger['media'][c]['media_id'] and [image['width'], image['height']] == [960, 640]
                assert image['content_kind'] == 'prototype_illustration' and image['prototype_granularity'] == 'base_vehicle'
        census[key] = rows
        series, rs = h.paged('/series', locale=locale); receipts += rs
        v.preserve_old_series(baseline['series_' + locale], series)
        census['series_' + locale] = sorted(map(v.series_projection, series), key=lambda r: r['id'])
    for path, key in [('/brands', 'brands'), ('/scales', 'scales')]:
        rows, rs = h.paged(path); receipts += rs
        assert sorted(rows, key=lambda r: r['id']) == sorted(baseline[key], key=lambda r: r['id'])
    generic, rs = h.paged('/manufacturers'); receipts += rs; v.generic_maker_scope(baseline, generic)
    old = {(r['locale'], r['manufacturer']['id']): r for r in baseline['manufacturer_details_ru_en']}
    known_ids = {uid for _, uid in old}
    def maker_read(pair):
        locale, uid = pair; d, receipt = h.get_json('/manufacturers/' + uid, locale=locale)
        p = h.maker_projection(d['manufacturer'])
        if uid == maker:
            assert d['item_count'] == len(mapping) and d['series'] == [] and p['public_logo_present']
            assert p['name'] == p['display_name'] == meta['display_name_' + locale] and p['description'] == meta['description_' + locale]
            body = h.inspect_image(d['manufacturer']['logo_url'], label='ICV Models own logo ' + locale,
                                   expected_dimensions=logo['expected_logo_dimensions'], require_transparency=True)
            assert body['sha256'] == logo['expected_logo_sha256'] and body['bytes'] == logo['expected_logo_byte_size']
        else:
            before = old[(locale, uid)]; assert p == before['manufacturer'] and d['item_count'] == before['item_count']; body = None
            expected_series = {r['id'] for r in baseline['series_' + locale] if r['manufacturer_id'] == uid}
            actual_series = [r['id'] for r in d['series']]
            assert len(actual_series) == len(set(actual_series)) and set(actual_series) == expected_series
        return {'locale': locale, 'manufacturer_id': uid, 'public_projection': p, 'item_count': d['item_count']}, receipt, body
    with ThreadPoolExecutor(max_workers=4) as pool:
        for d, receipt, body in pool.map(maker_read, [(loc, uid) for uid in sorted(known_ids | {maker}) for loc in ('en', 'ru')]):
            maker_checks.append(d); receipts.append(receipt)
            if body: logo_checks.append({'locale': d['locale'], 'body': body})
    def card_read(pair):
        locale, uid = pair; d, receipt = h.get_json('/items/' + uid, locale=locale); c = inverse[uid]
        projected = h.item_projection(d)
        listed = next(r for r in census['items_ru' if locale == 'ru' else 'items'] if r['id'] == uid)
        if c in gaps:
            assert d['primary_image'] is None and projected == listed; bodies = None
        else:
            projected['primary_image']['width'] = listed['primary_image']['width']
            projected['primary_image']['height'] = listed['primary_image']['height']
            assert projected == listed and [d['primary_image']['width'], d['primary_image']['height']] == [1536, 1024]
            fresh, rs = h.paged('/items', locale=locale, params={'manufacturer_id': maker, 'q': expected[c]['display_name_' + locale]})
            exact = next(r for r in fresh if r['id'] == uid); image = exact['primary_image']
            assert image['media_id'] == ledger['media'][c]['media_id'] and [image['width'], image['height']] == [960, 640]
            assert image['content_kind'] == 'prototype_illustration' and image['prototype_granularity'] == 'base_vehicle'
            gallery = h.inspect_image(image['url'], label='ICV gallery ' + uid + ' ' + locale, expected_dimensions=[960, 640])
            detail = h.inspect_image(d['primary_image']['url'], label='ICV detail ' + uid + ' ' + locale, expected_dimensions=[1536, 1024])
            bodies = {'gallery': gallery, 'detail': detail, 'grant_refresh_receipts': rs}
        return {'locale': locale, 'candidate_id': c, 'item_id': uid, 'image_bodies': bodies}, receipt
    with ThreadPoolExecutor(max_workers=4) as pool:
        for d, receipt in pool.map(card_read, [(loc, uid) for uid in sorted(inverse) for loc in ('en', 'ru')]):
            detail_checks.append(d); receipts.append(receipt)
            if d['image_bodies']: receipts.extend(d['image_bodies']['grant_refresh_receipts'])
    assert sha(Path(__file__).read_bytes()) == x['code_sha'] and sha((W/'production-mutation-ledger.json').read_bytes()) == x['ledger_sha']
    for name, digest in pins.items(): assert sha((W/name).read_bytes()) == digest, ('Input changed during capture', name)
    v.native_original_scope(approved, read('existing-native-source-trace-final.json')['rows'])
    result = {'schema': 'ICV_COMPLETED_FINAL_ANONYMOUS_SCOPE_V1', 'status': 'PASS_PUBLIC_SCOPE',
              'started_at_utc': started, 'completed_at_utc': now(), 'new_item_count': len(mapping),
              'new_primary_media_count': len(media), 'unique_native_originals': x['actual_counts']['unique_originals'],
              'remaining_image_gap_candidate_ids': sorted(gaps), 'global_public_census': census,
              'maker_checks': maker_checks, 'logo_checks': logo_checks, 'detail_checks': detail_checks,
              'request_receipts': receipts, 'JSON_successful_GET_count': len(receipts),
              'decoded_image_body_count': len(logo_checks) + sum(2 for r in detail_checks if r['image_bodies']),
              'transient_transport_recoveries': recoveries, 'input_pins': pins,
              'owner19_projection_sha256': x['owner_sha'], 'runtime_sha256': x['code_sha'],
              'framework_sha256': sha((W/'verify_public_result.py').read_bytes()), 'ledger_sha256_at_capture': x['ledger_sha'],
              'baseline_sha256': sha((W/'preflight-public-catalogue.json').read_bytes()),
              'old_item_count': len(baseline['items']), 'old_items_exact_RU_EN': True,
              'old_known_maker_count': len(known_ids), 'old_known_makers_exact_RU_EN': True,
              'old_series_count': len(baseline['series_en']), 'old_series_exact_RU_EN': True,
              'generic_manufacturer_listing_count': len(generic), 'generation_calls': 0,
              'original_SHA_evidence_scope': 'PINNED_ROOT_OWNER_UI_WITNESS_NOT_ANONYMOUS_ORIGINAL_DOWNLOAD',
              'cookies_or_authorization_used': False, 'signed_urls_persisted': False,
              'production_mutations': False, 'is_atomic_database_snapshot': False}
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'status': result['status'], 'cards': len(mapping), 'media': len(media), 'gaps': len(gaps),
                      'JSON_GETs': len(receipts), 'image_bodies': result['decoded_image_body_count'],
                      'sha256': sha(output.read_bytes())}))

if __name__ == '__main__': main()
