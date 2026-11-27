"""Soviet Remakes: scoped anonymous verification, after final Owner evidence is sealed.

No authenticated requests or mutations. Output is written only after every assertion.
"""
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import hashlib, importlib.util, json

W = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest()
now = lambda: datetime.now(timezone.utc).isoformat()
FIELDS = ('manufacturer_id','name','display_name_ru','display_name_en','description_ru','description_en','brand_id','scale_id','series_id','article_number','issue_number','prototype_model','colour_name','prototype_production_years','prototype_production_years_source','release_date','aliases','display_order','editorial_state')

def read(name):
    return json.loads((W / name).read_text())

def main():
    output = W / 'final-public-verification-actual.json'
    assert not output.exists(), 'Preserve prior capture; do not overwrite or silently rerun'
    initial_code_sha = sha(Path(__file__).read_bytes())
    initial_ledger_sha = sha((W / 'production-mutation-ledger.json').read_bytes())
    ledger = read('production-mutation-ledger.json')
    assert ledger['status'] == 'ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION'
    assert ledger['publication_scope_sealed'] is True
    inputs = ledger['final_verification_inputs']
    assert {'preflight-items-makers.json','preflight-series-after-modimio-logos.json','root-unified-catalogue-policy-and-metadata-plan.json','sealed-final-fields.json','owner-final-readback.json','root-final-source-disposition.json'} <= set(inputs)
    for name, digest in inputs.items():
        assert sha((W / name).read_bytes()) == digest, ('Final input changed', name)
    baseline = read('preflight-items-makers.json')
    series_base = read('preflight-series-after-modimio-logos.json')
    metadata = read('root-unified-catalogue-policy-and-metadata-plan.json')
    plan = read('sealed-final-fields.json')
    owner = read('owner-final-readback.json')
    expected = {r['candidate_id']: r['fields'] for r in plan['items']}
    source = read('root-final-source-disposition.json')
    assert source['source_rows'] == 78 and len(source['approved_candidate_ids']) == len(expected)
    assert set(source['approved_candidate_ids']) == set(expected)
    assert set(source['approved_candidate_ids']).isdisjoint(source['no_new_card_ids'])
    assert set(source['approved_candidate_ids']) | set(source['no_new_card_ids']) == {'REM-' + str(i).zfill(3) for i in range(1,79)}
    mapping = {r['candidate_id']: r['id'] for r in ledger['items']}
    assert len(expected) == len(plan['items']) == len(mapping) == len(ledger['items'])
    assert set(expected) == set(mapping) and len(set(mapping.values())) == len(mapping)
    maker = ledger['reference_manufacturer']['id']; series = ledger['single_series']['id']
    inverse = {i: c for c, i in mapping.items()}
    vectors = [[i, *[expected[inverse[i]][k] for k in FIELDS]] for i in sorted(inverse)]
    expected_sha = sha(json.dumps(vectors, ensure_ascii=False, separators=(',', ':')).encode())
    assert owner['actual_owner_projection_sha256'] == owner['expected_exact_sealed_plan_projection_sha256'] == expected_sha
    assert owner['mismatches'] == [] and owner['checked_fields'] == list(FIELDS)
    assert len(owner['UUIDs']) == len(set(owner['UUIDs'])) == len(mapping)
    assert set(owner['UUIDs']) == set(mapping.values()) and owner['actual_browser_authenticated_GET'] is True
    assert ledger['model_media_uploads'] == ledger['new_images_generated'] == 0
    framework = W.parent / 'modimio-pilot-20261127/verify_public_result.py'
    assert sha(framework.read_bytes()) == '6522198997b2f9ae77e404298d729c104d9f22ca5e76609f9fef88e8f05823cd'
    spec = importlib.util.spec_from_file_location('previous_public_guards', framework)
    v = importlib.util.module_from_spec(spec); spec.loader.exec_module(v)
    h = v.reviewed_public_helpers()
    # Retry only transient transport failures. HTTP errors and every semantic
    # assertion remain fail-closed. No mutations, credentials or alternate URLs.
    get_json_once = h.get_json
    transport_recoveries = []
    def resilient_get_json(path, *, locale='en', params=None):
        for attempt in range(1, 4):
            try:
                return get_json_once(path, locale=locale, params=params)
            except h.VerificationFailure as error:
                if 'transport failure (URL omitted)' not in str(error) or attempt == 3:
                    raise
                transport_recoveries.append({'path':path,'locale':locale,'failed_attempt':attempt,'error':'transient transport failure; same anonymous GET retried'})
    h.get_json = resilient_get_json
    started = now(); receipts = []; census = {}; maker_checks = []; series_checks = []
    for locale, key in [('en', 'items'), ('ru', 'items_ru')]:
        raw, rs = h.paged('/items', locale=locale); receipts += rs
        projected = sorted(map(h.item_projection, raw), key=lambda r: r['id'])
        v.preserve_old_items(baseline, projected, set(mapping.values()), locale)
        for row in projected:
            if row['id'] not in inverse: continue
            f = expected[inverse[row['id']]]
            assert row['name'] == f['display_name_' + locale] and row['manufacturer_id'] == maker
            assert row['series']['id'] == series and row['scale']['id'] == f['scale_id']
            assert (row['brand']['id'] if row['brand'] else None) == f['brand_id']
            for k in ('article_number','issue_number','prototype_model','colour_name','prototype_production_years','release_date','aliases'):
                assert row[k] == f[k], (row['id'], k)
            assert row['primary_image'] is None and row['merged_into_id'] is None
        assert len(projected) == 2791 + len(mapping)
        assert sum(r['primary_image'] is not None for r in projected) == 1356
        census[key] = projected
        current_series, rs = h.paged('/series', locale=locale); receipts += rs
        v.preserve_old_series(series_base['series_' + locale], current_series, {series})
        census['series_' + locale] = sorted(map(v.series_projection, current_series), key=lambda r:r['id'])
    for path, key in [('/brands', 'brands'), ('/scales', 'scales')]:
        rows, rs = h.paged(path); receipts += rs
        assert sorted(rows, key=lambda r:r['id']) == sorted(baseline[key], key=lambda r:r['id'])
    current_makers, rs = h.paged('/manufacturers'); receipts += rs
    assert {r['id'] for r in current_makers} == {r['id'] for r in baseline['generic_manufacturer_listing']} | {maker}
    def maker_detail(pair):
        loc, uid = pair; d, receipt = h.get_json('/manufacturers/' + uid, locale=loc)
        p = h.maker_projection(d['manufacturer'])
        if uid == maker:
            f = metadata['reference_manufacturer']
            assert p['name'] == p['display_name'] == f['display_name_' + loc] and p['description'] == f['description_' + loc]
            assert d['item_count'] == len(mapping) and len(d['series']) == 1 and d['series'][0]['id'] == series and p['public_logo_present'] is True
        else:
            before = next(r for r in baseline['manufacturer_details_ru_en'] if r['locale'] == loc and r['manufacturer']['id'] == uid)
            assert p == before['manufacturer'] and d['item_count'] == before['item_count']
        return {'locale':loc,'manufacturer_id':uid,'public_projection':p,'item_count':d['item_count']}, receipt
    old_makers = {r['manufacturer']['id'] for r in baseline['manufacturer_details_ru_en']}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for detail, receipt in pool.map(maker_detail, [(loc, uid) for uid in sorted(old_makers | {maker}) for loc in ('en','ru')]):
            maker_checks.append(detail); receipts.append(receipt)
    for loc in ('en','ru'):
        d, receipt = h.get_json('/series/' + series, locale=loc); receipts.append(receipt)
        p = v.series_projection(d['series']); f = metadata['single_series']
        assert d['item_count'] == len(mapping) and p['manufacturer_id'] == maker and p['public_logo_present']
        assert p['name'] == p['display_name'] == f['display_name_' + loc] and p['description'] == f['description_' + loc]
        for k in ('release_state','catalogue_completeness','expected_item_count','release_start','release_end','release_date_precision'):
            assert p[k] == f[k]
        series_checks.append({'locale':loc,'public_projection':p,'item_count':d['item_count']})
    def item_detail(pair):
        loc, uid = pair; d, receipt = h.get_json('/items/' + uid, locale=loc)
        assert h.item_projection(d) == next(r for r in census['items_ru' if loc == 'ru' else 'items'] if r['id'] == uid)
        assert d['primary_image'] is None
        return receipt
    with ThreadPoolExecutor(max_workers=4) as pool:
        receipts += list(pool.map(item_detail, [(loc,uid) for uid in sorted(inverse) for loc in ('en','ru')]))
    assert sha(Path(__file__).read_bytes()) == initial_code_sha
    assert sha((W / 'production-mutation-ledger.json').read_bytes()) == initial_ledger_sha
    for name, digest in inputs.items():
        assert sha((W / name).read_bytes()) == digest, ('Final input changed during capture', name)
    result = {'schema':'SOVIET_REMAKES_FINAL_ANONYMOUS_SCOPE_VERIFICATION_V1','status':'PASS_PUBLIC_SCOPE','started_at_utc':started,'completed_at_utc':now(),'new_item_count':len(mapping),'new_primary_media_count':0,'transient_transport_recoveries':transport_recoveries,'global_public_census':census,'maker_checks':maker_checks,'series_checks':series_checks,'request_receipts':receipts,'input_pins':inputs,'ledger_sha256_at_capture':initial_ledger_sha,'runtime_sha256':initial_code_sha,'old_2791_items_exact_RU_EN':True,'old_19_makers_exact_RU_EN':True,'old_13_series_exact_RU_EN':True,'is_atomic_database_snapshot':False,'cookies_or_authorization_used':False,'signed_urls_persisted':False,'production_mutations':False,'logo_body_verification_scope':'Separate pinned ordinary Owner and anonymous RU/EN logo body receipts; this capture checks current logo presence.'}
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'status':result['status'],'new_items':len(mapping),'new_images':0,'requests':len(receipts),'sha256':sha(output.read_bytes())}))

if __name__ == '__main__':
    main()
