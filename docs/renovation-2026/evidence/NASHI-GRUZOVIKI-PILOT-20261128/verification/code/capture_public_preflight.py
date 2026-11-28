#!/usr/bin/env python3
"""Fresh NG anonymous preflight after actual ICV final PASS.

Prepared only. Import performs no HTTP. Root must explicitly invoke with the
exact independently reviewed ICV final receipt SHA. No production mutation,
image download, generation or guessed historical inventory is performed.
"""
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib
import importlib.util
import json
import re

W = Path(__file__).resolve().parent
PRIOR = W.parent / 'icv-models-pilot-20261128'
sha = lambda raw: hashlib.sha256(raw).hexdigest()
now = lambda: datetime.now(timezone.utc).isoformat()
EXPECTED_ITEMS, EXPECTED_REFS = 3716, 1367
EXPECTED_KNOWN_MAKERS, EXPECTED_GENERIC_MAKERS = 29, 20
EXPECTED_SERIES, EXPECTED_BRANDS, EXPECTED_SCALES = 14, 50, 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--expected-prior-sha256', required=True,
        help='Exact root-reviewed SHA256 of ICV final-public-verification-actual.json')
    args = parser.parse_args()
    assert re.fullmatch('[0-9a-f]{64}', args.expected_prior_sha256), 'Explicit ICV final SHA is mandatory'
    output, summary_path = W / 'preflight-public-catalogue.json', W / 'preflight-summary.json'
    assert not output.exists() and not summary_path.exists(), 'Never overwrite a preflight'
    runtime_sha = sha(Path(__file__).read_bytes())
    prior_path = PRIOR / 'final-public-verification-actual.json'
    prior_raw = prior_path.read_bytes()
    assert sha(prior_raw) == args.expected_prior_sha256, 'ICV final receipt SHA differs'
    prior = json.loads(prior_raw)
    assert prior['status'] == 'PASS_PUBLIC_SCOPE'
    assert (prior['new_item_count'], prior['new_primary_media_count'], prior['unique_native_originals']) == (88, 2, 2)
    assert len(prior['remaining_image_gap_candidate_ids']) == 86
    assert prior['generation_calls'] == 0
    assert prior['old_item_count'] == 3628 and prior['old_known_maker_count'] == 28 and prior['old_series_count'] == 14
    assert all(prior[key] is True for key in ('old_items_exact_RU_EN', 'old_known_makers_exact_RU_EN', 'old_series_exact_RU_EN'))
    assert prior['generic_manufacturer_listing_count'] == EXPECTED_GENERIC_MAKERS
    assert prior['cookies_or_authorization_used'] is False and prior['production_mutations'] is False
    assert prior['signed_urls_persisted'] is False
    # Current ICV scripts must still be exactly the scripts that produced that
    # particular successful receipt; a stale PASS from another code version fails.
    prior_adapter_path = PRIOR / 'capture_and_verify_public.py'
    prior_framework_path = PRIOR / 'verify_public_result.py'
    assert sha(prior_adapter_path.read_bytes()) == prior['runtime_sha256'], 'ICV capture code drift'
    assert sha(prior_framework_path.read_bytes()) == prior['framework_sha256'], 'ICV guard code drift'
    baseline_path = PRIOR / 'preflight-public-catalogue.json'
    baseline_raw = baseline_path.read_bytes()
    assert sha(baseline_raw) == prior['baseline_sha256'], 'ICV prior baseline drift'
    baseline = json.loads(baseline_raw)
    assert baseline['total'] == len(baseline['items']) == len(baseline['items_ru']) == 3628
    assert baseline['primary_media_reference_count'] == 1365
    assert len(baseline['brands']) == EXPECTED_BRANDS and len(baseline['scales']) == EXPECTED_SCALES
    spec = importlib.util.spec_from_file_location('ng_prior_icv_reviewed_guards', prior_framework_path)
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)  # definitions only, no HTTP
    assert v.BASELINE_SHA256 == prior['baseline_sha256']
    h = v.reviewed_public_helpers()  # hash-guarded definitions only
    started, result, receipts = now(), {}, []
    for locale, key in [('en', 'items'), ('ru', 'items_ru')]:
        raw, rs = h.paged('/items', locale=locale)
        receipts += rs
        rows = sorted(map(h.item_projection, raw), key=lambda r: r['id'])
        assert rows == prior['global_public_census'][key], 'Item drift since ICV final ' + locale
        result[key] = rows
        raw, rs = h.paged('/series', locale=locale)
        receipts += rs
        rows = sorted(map(v.series_projection, raw), key=lambda r: r['id'])
        assert rows == prior['global_public_census']['series_' + locale], 'Series drift since ICV final ' + locale
        assert len(rows) == EXPECTED_SERIES
        result['series_' + locale] = rows
    assert len(result['items']) == len(result['items_ru']) == EXPECTED_ITEMS
    assert sum(r['primary_image'] is not None for r in result['items']) == EXPECTED_REFS
    assert {r['id'] for r in result['items']} == {r['id'] for r in result['items_ru']}
    for path, key, count in [('/brands', 'brands', EXPECTED_BRANDS), ('/scales', 'scales', EXPECTED_SCALES)]:
        rows, rs = h.paged(path)
        receipts += rs
        assert len(rows) == count and sorted(rows, key=lambda r: r['id']) == sorted(baseline[key], key=lambda r: r['id'])
        result[key] = rows
    generic, rs = h.paged('/manufacturers')
    receipts += rs
    expected_listing = {r['id'] for r in baseline['generic_manufacturer_listing']} | {v.MAKER}
    old = {(r['locale'], r['manufacturer_id']): r for r in prior['maker_checks']}
    ids = {uid for _, uid in old}
    assert len(old) == len(prior['maker_checks']) == 2 * EXPECTED_KNOWN_MAKERS
    assert len(ids) == EXPECTED_KNOWN_MAKERS
    assert all((locale, uid) in old for locale in ('en', 'ru') for uid in ids)
    assert len(expected_listing) == EXPECTED_GENERIC_MAKERS and expected_listing <= ids
    assert len(generic) == len({r['id'] for r in generic}) == EXPECTED_GENERIC_MAKERS
    assert {r['id'] for r in generic} == expected_listing, 'Generic manufacturer-list drift'
    def maker_read(pair):
        locale, uid = pair
        d, receipt = h.get_json('/manufacturers/' + uid, locale=locale)
        projection = h.maker_projection(d['manufacturer'])
        before = old[(locale, uid)]
        assert projection == before['public_projection'] and d['item_count'] == before['item_count'], 'Known manufacturer drift'
        expected_series = {r['id'] for r in result['series_' + locale] if r['manufacturer_id'] == uid}
        actual_series = [r['id'] for r in d['series']]
        assert len(actual_series) == len(set(actual_series)) and set(actual_series) == expected_series
        return {'locale': locale, 'manufacturer': projection, 'item_count': d['item_count']}, receipt
    details = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for detail, receipt in pool.map(maker_read, [(loc, uid) for uid in sorted(ids) for loc in ('en', 'ru')]):
            details.append(detail)
            receipts.append(receipt)
    # Match maker identity only. Shared vehicle prototypes/cross-brand source
    # titles never imply an existing NG maker or an alias of MODIMIO/DeAgostini.
    pattern = re.compile(r'наши[\s\-]*грузовик|\bnashi[\s\-]*gruzoviki\b|\bour[\s\-]*trucks\b', re.I)
    candidates = [r['manufacturer'] for r in details if pattern.search(
        (r['manufacturer']['name'] or '') + ' ' + (r['manufacturer']['display_name'] or ''))]
    assert candidates == [], 'Existing public NG identity requires reconciliation'
    assert sha(Path(__file__).read_bytes()) == runtime_sha
    assert sha(prior_path.read_bytes()) == args.expected_prior_sha256
    assert sha(prior_adapter_path.read_bytes()) == prior['runtime_sha256']
    assert sha(prior_framework_path.read_bytes()) == prior['framework_sha256']
    assert sha(baseline_path.read_bytes()) == prior['baseline_sha256']
    result.update(schema='NASHI_GRUZOVIKI_FRESH_ANONYMOUS_PREFLIGHT_V1',
        status='PASS_EXACT_POST_ICV_CATALOGUE', started_at_utc=started, completed_at_utc=now(),
        total=EXPECTED_ITEMS, primary_media_reference_count=EXPECTED_REFS,
        manufacturer_details_ru_en=details, generic_manufacturer_listing=[h.maker_projection(r) for r in generic],
        target_public_candidates=candidates, previous_final_capture_sha256=args.expected_prior_sha256,
        previous_final_capture_code_sha256=prior['runtime_sha256'], previous_final_framework_sha256=prior['framework_sha256'],
        request_receipts=receipts, runtime_sha256=runtime_sha, signed_urls_persisted=False,
        cookies_or_authorization_used=False, production_mutations=False, is_atomic_database_snapshot=False)
    raw = (json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    summary = {k: result[k] for k in ('status', 'started_at_utc', 'completed_at_utc', 'total',
        'primary_media_reference_count', 'target_public_candidates', 'previous_final_capture_sha256')}
    summary.update(known_makers=EXPECTED_KNOWN_MAKERS, generic_listing=EXPECTED_GENERIC_MAKERS,
        series=EXPECTED_SERIES, brands=EXPECTED_BRANDS, scales=EXPECTED_SCALES,
        request_count=len(receipts), sha256=sha(raw), runtime_sha256=runtime_sha)
    with output.open('xb') as stream:
        stream.write(raw)
    with summary_path.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
