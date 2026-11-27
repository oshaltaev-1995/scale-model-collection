"""Fresh anonymous preflight after the completed Soviet Remakes run."""
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import importlib.util, hashlib, json, re

W = Path(__file__).resolve().parent
P = W.parent / 'soviet-remakes-pilot-20261127'
sha = lambda b: hashlib.sha256(b).hexdigest()
now = lambda: datetime.now(timezone.utc).isoformat()

def main():
    output = W / 'preflight-public-catalogue.json'
    assert not output.exists()
    previous_raw = (P / 'final-public-verification-actual.json').read_bytes()
    assert sha(previous_raw) == '2d02bb0a93cd9c3066d2e47f0f7056402dcb2946fc56d474da331cf59cca0ab6'
    previous = json.loads(previous_raw)
    assert previous['status'] == 'PASS_PUBLIC_SCOPE'
    framework = W.parent / 'modimio-pilot-20261127/verify_public_result.py'
    assert sha(framework.read_bytes()) == '6522198997b2f9ae77e404298d729c104d9f22ca5e76609f9fef88e8f05823cd'
    spec = importlib.util.spec_from_file_location('reviewed_public_guards', framework)
    v = importlib.util.module_from_spec(spec); spec.loader.exec_module(v)
    h = v.reviewed_public_helpers()
    started = now(); result = {}; receipts = []
    for locale, item_key in [('en','items'), ('ru','items_ru')]:
        rows, rs = h.paged('/items', locale=locale); receipts += rs
        projected = sorted(map(h.item_projection, rows), key=lambda r:r['id'])
        assert projected == previous['global_public_census'][item_key], 'Item drift since prior final capture'
        result[item_key] = projected
        rows, rs = h.paged('/series', locale=locale); receipts += rs
        projected = sorted(map(v.series_projection, rows), key=lambda r:r['id'])
        assert projected == previous['global_public_census']['series_' + locale], 'Series drift'
        result['series_' + locale] = projected
    assert len(result['items']) == 2845 and sum(r['primary_image'] is not None for r in result['items']) == 1356
    old_baseline = json.loads((P / 'preflight-items-makers.json').read_text())
    for path, key in [('/brands','brands'), ('/scales','scales')]:
        rows, rs = h.paged(path); receipts += rs
        assert sorted(rows, key=lambda r:r['id']) == sorted(old_baseline[key], key=lambda r:r['id'])
        result[key] = rows
    generic, rs = h.paged('/manufacturers'); receipts += rs
    old_makers = {(r['locale'],r['manufacturer_id']):r for r in previous['maker_checks']}
    ids = {uid for _,uid in old_makers}
    # The public listing and the known directly addressable maker set differ.
    # Preserve each independently against its actual prior endpoint projection.
    expected_listing_ids = {r['id'] for r in old_baseline['generic_manufacturer_listing']} | {'03b4e264-e382-4da3-88c6-d8c62f3ba9e9'}
    assert len(ids) == 20 and {r['id'] for r in generic} == expected_listing_ids
    assert expected_listing_ids <= ids
    def detail(pair):
        locale, uid = pair
        d, receipt = h.get_json('/manufacturers/' + uid, locale=locale)
        projection = h.maker_projection(d['manufacturer']); before = old_makers[(locale,uid)]
        assert projection == before['public_projection'] and d['item_count'] == before['item_count'], 'Maker drift'
        return {'locale':locale,'manufacturer':projection,'item_count':d['item_count']}, receipt
    details = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for d, receipt in pool.map(detail, [(loc,uid) for uid in sorted(ids) for loc in ('en','ru')]):
            details.append(d); receipts.append(receipt)
    pattern = re.compile(r'Русск.{0,6}миниат|Russian.{0,4}Miniatur|Russkaya.{0,4}Miniat', re.I)
    candidates = [r['manufacturer'] for r in details if r['locale']=='en' and pattern.search((r['manufacturer']['name'] or '') + ' ' + (r['manufacturer']['display_name'] or ''))]
    result.update(schema='RUSSKAYA_MINIATYURA_FRESH_ANONYMOUS_PREFLIGHT_V1', status='PASS_EXACT_POST_SOVIET_REMAKES_CATALOGUE',
                  started_at_utc=started, completed_at_utc=now(), total=2845, primary_media_reference_count=1356,
                  manufacturer_details_ru_en=details, generic_manufacturer_listing=[h.maker_projection(r) for r in generic],
                  target_public_candidates=candidates, previous_final_capture_sha256=sha(previous_raw), request_receipts=receipts,
                  signed_urls_persisted=False, cookies_or_authorization_used=False, production_mutations=False,
                  is_atomic_database_snapshot=False)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    summary = {k:result[k] for k in ('status','started_at_utc','completed_at_utc','total','primary_media_reference_count','target_public_candidates')}
    summary.update(known_makers=20, series=14, brands=len(result['brands']), scales=len(result['scales']),
                   request_count=len(receipts), sha256=sha(output.read_bytes()))
    (W / 'preflight-summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(summary, ensure_ascii=False))

if __name__ == '__main__':
    main()
