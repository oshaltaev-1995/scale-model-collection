"""Root-owned actual final Vector Models adapter. Anonymous reads only after actual scope freeze."""
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import hashlib, importlib.util, json

W = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest()
now = lambda: datetime.now(timezone.utc).isoformat()
MANDATORY = {'preflight-public-catalogue.json','manufacturer-plan.json','sealed-final-fields.json',
             'root-final-source-disposition.json','owner-final-readback.json','approved-existing-image-plan.json',
             'root-media-visual-adoptions.json','existing-native-source-trace-final.json',
             'own-logos-and-names-preflight.json','logo-actual-owner-activation.json','logo-actual-public-ru-en.json',
             'verify_public_result.py','input-integrity.json','structural-validation.json',
             'source325-final-factual-review.json','existing-media-audit-final.json'}

def read(name):
    return json.loads((W / name).read_text())

def main():
    output = W / 'final-public-verification-actual.json'
    assert not output.exists(), 'Do not overwrite an actual capture'
    code_sha = sha(Path(__file__).read_bytes())
    ledger_sha = sha((W / 'production-mutation-ledger.json').read_bytes())
    ledger = read('production-mutation-ledger.json')
    assert ledger['status'] == 'ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION'
    assert ledger['publication_scope_sealed'] is True
    pins = ledger['final_verification_inputs']; assert MANDATORY <= set(pins)
    intake = read('input-integrity.json')
    source_paths = {'research-input/'+row['path'] for row in intake['members']}
    assert len(source_paths) == len(intake['members']) == 25
    assert all(name.startswith('research-input/VECTOR_MODELS_OMA_VERSTAS_RESEARCH_2026-11-22/')
               and not Path(name).is_absolute() and '..' not in Path(name).parts for name in source_paths)
    assert source_paths <= set(pins), 'All extracted originals must be pinned'
    assert all(pins['research-input/'+row['path']] == row['sha256'] for row in intake['members'])
    for name, digest in pins.items():
        assert sha((W / name).read_bytes()) == digest, ('Input changed',name)
    framework = W / 'verify_public_result.py'
    assert sha(framework.read_bytes()) == '547ec6fa56443edf9232c636d01dc416fa486976e6dded35e03a12d14db874aa'
    spec = importlib.util.spec_from_file_location('vector_pure_final_guards', framework)
    v = importlib.util.module_from_spec(spec); spec.loader.exec_module(v)
    baseline = read('preflight-public-catalogue.json'); assert sha((W/'preflight-public-catalogue.json').read_bytes()) == v.BASELINE_SHA256
    plan = read('sealed-final-fields.json'); source = read('root-final-source-disposition.json')
    # Adapter aliases preserve the exact sealed bytes. Framework's held set is
    # exactly the empty-target HOLD sources; mapped support or derived executions
    # remain outside that held set.
    expected = v.source_scope({'status':plan['status'],'rows':plan['items']},
                              {**source,'hold_source_ids':source['no_new_card_source_ids']}, baseline)
    mapping = v.actual_card_scope(ledger,expected)
    owner_sha = v.owner_scope(read('owner-final-readback.json'),expected,mapping)
    approved = read('approved-existing-image-plan.json')['rows']
    adoptions = read('root-media-visual-adoptions.json')['adoptions']
    gaps = v.media_scope(approved,ledger['media'],mapping,baseline,adoptions)
    v.native_original_scope(approved,read('existing-native-source-trace-final.json')['rows'])
    maker = ledger['manufacturer']['id']; inverse = {uid:c for c,uid in mapping.items()}
    media = {p['candidate_id']:p for p in approved}
    meta = read('manufacturer-plan.json')
    logo = next(r for r in read('own-logos-and-names-preflight.json')['source_assets'] if r['locale_file']=='ru')
    logo_owner = read('logo-actual-owner-activation.json')
    assert logo_owner['state'] == 'succeeded' and logo_owner['actual_owner_original_sha_verified'] is True
    assert logo_owner['target_id'] == maker and logo_owner['target_kind'] == 'manufacturer'
    assert logo_owner['actual_owner_original_sha256'] == logo['source_sha256']
    assert logo_owner['operation_id'] == ledger['logo']['operation_id'] and logo_owner['logo_id'] == ledger['logo']['logo_id']
    assert logo_owner['history_version_count'] == logo_owner['filechooser_setFiles_calls'] == logo_owner['save_activate_clicks'] == 1
    h = v.reviewed_public_helpers(); once = h.get_json; recoveries = []
    def resilient(path, *, locale='en', params=None):
        for attempt in range(1,4):
            try: return once(path,locale=locale,params=params)
            except h.VerificationFailure as error:
                if 'transport failure (URL omitted)' not in str(error) or attempt == 3: raise
                recoveries.append({'path':path,'locale':locale,'failed_attempt':attempt})
    h.get_json = resilient
    started = now(); receipts = []; census = {}; maker_checks = []; logo_checks = []; detail_checks = []
    for locale,key in [('en','items'),('ru','items_ru')]:
        raw,rs = h.paged('/items',locale=locale); receipts += rs
        rows = sorted(map(h.item_projection,raw),key=lambda r:r['id'])
        v.preserve_old_items(baseline,rows,set(inverse),locale)
        assert len(rows) == len(baseline['items']) + len(mapping)
        assert sum(r['primary_image'] is not None for r in rows) == baseline['primary_media_reference_count'] + len(media)
        for row in rows:
            if row['id'] not in inverse: continue
            c = inverse[row['id']]; f = expected[c]
            assert row['name'] == f['display_name_'+locale] and row['manufacturer_id'] == maker
            assert row['series'] is None and row['scale']['id'] == f['scale_id']
            assert (row['brand']['id'] if row['brand'] else None) == f['brand_id']
            for k in ('article_number','issue_number','prototype_model','colour_name','prototype_production_years','release_date','aliases'):
                assert row[k] == f[k], (c,k)
            assert row['merged_into_id'] is None
            image = row['primary_image']
            if c in gaps: assert image is None
            else:
                assert image['media_id'] == ledger['media'][c]['media_id'] and [image['width'],image['height']] == [960,640]
                assert image['content_kind'] == 'prototype_illustration' and image['prototype_granularity'] == 'base_vehicle'
        census[key] = rows
        series,rs = h.paged('/series',locale=locale); receipts += rs
        v.preserve_old_series(baseline['series_'+locale],series)
        census['series_'+locale] = sorted(map(v.series_projection,series),key=lambda r:r['id'])
    for path,key in [('/brands','brands'),('/scales','scales')]:
        rows,rs = h.paged(path); receipts += rs
        assert sorted(rows,key=lambda r:r['id']) == sorted(baseline[key],key=lambda r:r['id'])
    generic,rs = h.paged('/manufacturers'); receipts += rs; v.generic_maker_scope(baseline,generic)
    old = {(r['locale'],r['manufacturer']['id']):r for r in baseline['manufacturer_details_ru_en']}
    known_ids = {uid for _,uid in old}
    def maker_read(pair):
        locale,uid = pair; d,receipt = h.get_json('/manufacturers/'+uid,locale=locale)
        p = h.maker_projection(d['manufacturer'])
        if uid == maker:
            assert d['item_count'] == len(mapping) and d['series'] == [] and p['public_logo_present']
            assert p['name'] == p['display_name'] == meta['display_name_'+locale] and p['description'] == meta['description_'+locale]
            body = h.inspect_image(d['manufacturer']['logo_url'],label='Vector Models own logo '+locale,
                                   expected_dimensions=logo['expected_logo_dimensions'],require_transparency=True)
            assert body['sha256'] == logo['expected_logo_sha256'] and body['bytes'] == logo['expected_logo_byte_size']
        else:
            before = old[(locale,uid)]; assert p == before['manufacturer'] and d['item_count'] == before['item_count']; body = None
            expected_series = {r['id'] for r in baseline['series_'+locale] if r['manufacturer_id'] == uid}
            actual_series = [r['id'] for r in d['series']]
            assert len(actual_series) == len(set(actual_series)) and set(actual_series) == expected_series
        return {'locale':locale,'manufacturer_id':uid,'public_projection':p,'item_count':d['item_count']},receipt,body
    with ThreadPoolExecutor(max_workers=4) as pool:
        for d,receipt,body in pool.map(maker_read,[(loc,uid) for uid in sorted(known_ids|{maker}) for loc in ('en','ru')]):
            maker_checks.append(d); receipts.append(receipt)
            if body: logo_checks.append({'locale':d['locale'],'body':body})
    def card_read(pair):
        locale,uid = pair; d,receipt = h.get_json('/items/'+uid,locale=locale); c = inverse[uid]
        projected = h.item_projection(d)
        listed = next(r for r in census['items_ru' if locale=='ru' else 'items'] if r['id']==uid)
        # Detail and list have distinct derivative dimensions; all other stable
        # public image fields and the exact actual media UUID must agree.
        if c in gaps:
            assert d['primary_image'] is None and projected == listed; bodies = None
        else:
            projected['primary_image']['width'] = listed['primary_image']['width']
            projected['primary_image']['height'] = listed['primary_image']['height']
            assert projected == listed
            assert [d['primary_image']['width'],d['primary_image']['height']] == [1536,1024]
            fresh,rs = h.paged('/items',locale=locale,params={'manufacturer_id':maker,'q':expected[c]['display_name_'+locale]})
            exact = next(r for r in fresh if r['id']==uid)
            image = exact['primary_image']
            assert image['media_id'] == ledger['media'][c]['media_id']
            assert [image['width'],image['height']] == [960,640]
            assert image['content_kind'] == 'prototype_illustration' and image['prototype_granularity'] == 'base_vehicle'
            gallery = h.inspect_image(exact['primary_image']['url'],label='Vector Models gallery '+uid+' '+locale,expected_dimensions=[960,640])
            detail = h.inspect_image(d['primary_image']['url'],label='Vector Models detail '+uid+' '+locale,expected_dimensions=[1536,1024])
            bodies = {'gallery':gallery,'detail':detail,'grant_refresh_receipts':rs}
        return {'locale':locale,'candidate_id':c,'item_id':uid,'image_bodies':bodies},receipt
    with ThreadPoolExecutor(max_workers=4) as pool:
        for d,receipt in pool.map(card_read,[(loc,uid) for uid in sorted(inverse) for loc in ('en','ru')]):
            detail_checks.append(d); receipts.append(receipt)
            if d['image_bodies']: receipts.extend(d['image_bodies']['grant_refresh_receipts'])
    assert sha(Path(__file__).read_bytes()) == code_sha and sha((W/'production-mutation-ledger.json').read_bytes()) == ledger_sha
    for name,digest in pins.items(): assert sha((W/name).read_bytes()) == digest, ('Input changed during capture',name)
    v.native_original_scope(approved,read('existing-native-source-trace-final.json')['rows'])
    result = {'schema':'Vector Models_COMPLETED_FINAL_ANONYMOUS_SCOPE_V1','status':'PASS_PUBLIC_SCOPE','started_at_utc':started,'completed_at_utc':now(),
              'new_item_count':len(mapping),'new_primary_media_count':len(media),'remaining_image_gap_candidate_ids':sorted(gaps),
              'global_public_census':census,'maker_checks':maker_checks,'logo_checks':logo_checks,'detail_checks':detail_checks,
              'request_receipts':receipts,'transient_transport_recoveries':recoveries,'input_pins':pins,'owner19_projection_sha256':owner_sha,
              'runtime_sha256':code_sha,'ledger_sha256_at_capture':ledger_sha,'framework_sha256':sha(framework.read_bytes()),
              'old_3392_items_exact_RU_EN':True,'old_27_known_makers_exact_RU_EN':True,'old_14_series_exact_RU_EN':True,
              'cookies_or_authorization_used':False,'signed_urls_persisted':False,'production_mutations':False,'is_atomic_database_snapshot':False}
    output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'status':result['status'],'new_items':len(mapping),'new_images':len(media),'gaps':len(gaps),'json_requests':len(receipts),'sha256':sha(output.read_bytes())}))

if __name__ == '__main__': main()
