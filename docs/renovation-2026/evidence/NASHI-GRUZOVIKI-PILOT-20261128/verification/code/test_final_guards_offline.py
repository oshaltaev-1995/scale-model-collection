#!/usr/bin/env python3
"""NG pure guards and terminal adapter tests: ZERO real HTTP.

Publication UUIDs, maker, frozen ledger, Owner19, images and counts in ordinary
fixtures are explicitly synthetic. Retained source45 metadata remains factual.
Technical fixture images are solid test pixels, not catalogue assets. Temporary
fixture files are deleted. --require-actual-inputs adds real frozen LOCAL checks;
it still performs no HTTP and does not write a public PASS receipt.
"""
from __future__ import annotations
import argparse
import copy
import hashlib
import importlib.util
import io
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import uuid5, NAMESPACE_URL
from PIL import Image

W = Path(__file__).resolve().parent
sha = lambda raw: hashlib.sha256(raw).hexdigest()
read = lambda p: json.loads(p.read_text(encoding='utf-8'))
checks = []


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, W / filename)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


v = module('ng_offline_pure', 'verify_public_result.py')
a = module('ng_offline_adapter', 'capture_and_verify_public.py')
h = v.reviewed_public_helpers()  # imports definitions only; requests are mocked below
assert sha((W / 'field-review-proposal45-unbound.json').read_bytes()) == '760b848b3938690957422beea74e700273afa08775111903d3619a66957503d5'
assert sha((W / 'source45-finite-factual-review.json').read_bytes()) == '25da7c340dbab23dbea24a86eac0268402126e28048e802e3f0d6fafe6ba5a93'
proposal = read(W / 'field-review-proposal45-unbound.json')
source45 = read(W / 'source45-finite-factual-review.json')
uid = lambda label: str(uuid5(NAMESPACE_URL, 'NG-OFFLINE-FIXTURE-NOT-ACTUAL:' + label))
MAKER = uid('NEW-MAKER')
EXPECTED = {r['candidate_id']: {**r['catalogue_fields'], 'manufacturer_id': MAKER} for r in proposal['items']}
MAPPING = {c: uid(c) for c in EXPECTED}
LOOKUP = read(W.parent / 'vector-models-pilot-20261128/preflight-public-catalogue.json')
MEDIA_IDS = sorted(v.POTENTIAL_MEDIA_CANDIDATES)
old_makers = [uid('OLD-MAKER-' + str(i)) for i in range(3)]
meta = {'display_name_ru': 'Наши Грузовики', 'display_name_en': 'Nashi Gruzoviki',
        'description_ru': 'SYNTHETIC metadata fixture', 'description_en': 'SYNTHETIC metadata fixture'}


def check(label, operation, reject=False):
    try:
        result = operation()
    except (AssertionError, v.VerificationFailure, h.VerificationFailure, KeyError, ValueError, TypeError, IndexError) as exc:
        if not reject:
            raise
        checks.append({'name': label, 'status': 'PASS_REJECTED', 'exception_type': type(exc).__name__})
        return None
    assert not reject, 'Unexpected acceptance: ' + label
    checks.append({'name': label, 'status': 'PASS_ACCEPTED'})
    return result


def changed(document, keys, value):
    result = copy.deepcopy(document)
    node = result
    for key in keys[:-1]:
        node = node[key]
    node[keys[-1]] = value
    return result


def pixels(size, fmt, colour=(24, 40, 60), transparent=False):
    im = Image.new('RGBA' if transparent else 'RGB', size, (*colour, 0) if transparent else colour)
    if transparent:
        im.putpixel((size[0] // 2, size[1] // 2), (*colour, 255))
    stream = io.BytesIO()
    im.save(stream, format=fmt, lossless=True)
    return stream.getvalue()


def image_projection(media_id):
    return {'media_id': media_id, 'media_type': 'image', 'width': 960, 'height': 640,
            'view_type': None, 'content_kind': 'prototype_illustration', 'prototype_granularity': 'base_vehicle',
            'alt_text': None, 'attribution_required': False, 'public_attribution': None}


def item_raw(ordinal, locale, candidate=None):
    f = EXPECTED[candidate] if candidate else None
    maker = MAKER if f else old_makers[ordinal % 3]
    row = {k: f[k] if f else None for k in ('article_number', 'issue_number', 'prototype_model',
            'prototype_production_years', 'colour_name', 'release_date')}
    row.update(id=MAPPING[candidate] if f else uid('OLD-ITEM-' + str(ordinal)),
        name=f['display_name_' + locale] if f else 'SYNTHETIC old item ' + str(ordinal) + ' ' + locale,
        aliases=[], created_at='FIXTURE_CREATED', updated_at='FIXTURE_UPDATED', merged_into_id=None, merged_at=None,
        manufacturer={'id': maker, 'name': meta['display_name_' + locale] if f else 'SYNTHETIC old maker ' + maker},
        brand=next(({'id': r['id'], 'name': r['name']} for r in LOOKUP['brands'] if f and r['id'] == f['brand_id']), None),
        scale=next({k: r[k] for k in ('id', 'denominator', 'display_name')} for r in LOOKUP['scales'] if not f or r['id'] == f['scale_id']),
        series=None, primary_image=None)
    if not f and ordinal < 4:
        row['primary_image'] = {**image_projection(uid('OLD-MEDIA-' + str(ordinal))), 'url': 'fixture://old-image'}
    return row


def baseline_fixture():
    series = {k: None for k in v.SERIES_FIELDS}
    series.update(id=uid('OLD-SERIES'), manufacturer_id=old_makers[0], name='SYNTHETIC old series',
                  created_at='FIXTURE_CREATED', updated_at='FIXTURE_UPDATED', public_logo_present=False)
    baseline = {'fixture_kind': 'SYNTHETIC_NOT_ACTUAL_BASELINE', 'total': 106, 'primary_media_reference_count': 4,
        'items': [h.item_projection(item_raw(i, 'en')) for i in range(106)],
        'items_ru': [h.item_projection(item_raw(i, 'ru')) for i in range(106)],
        'series_en': [copy.deepcopy(series)], 'series_ru': [copy.deepcopy(series)],
        'brands': LOOKUP['brands'], 'scales': LOOKUP['scales'], 'target_public_candidates': [],
        'generic_manufacturer_listing': [{'id': r} for r in old_makers[:2]], 'manufacturer_details_ru_en': []}
    for locale in ('ru', 'en'):
        for maker in old_makers:
            p = {k: None for k in ('logo_source_url', 'logo_attribution')}
            p.update(id=maker, name='SYNTHETIC old maker ' + maker, display_name='SYNTHETIC old maker ' + maker,
                created_at='FIXTURE_CREATED', updated_at='FIXTURE_UPDATED', description='SYNTHETIC', item_count=0,
                series_count=0, is_catalogue_placeholder=False, public_logo_present=False)
            baseline['manufacturer_details_ru_en'].append({'locale': locale, 'manufacturer': p,
                'item_count': sum(r['manufacturer_id'] == maker for r in baseline['items'])})
    return baseline


B = baseline_fixture()
PLAN = {'status': 'SEALED_SYNTHETIC_ONLY', 'rows': [{'candidate_id': c, 'fields': f} for c, f in EXPECTED.items()]}
DISPOSITION = {'source_rows': 45, 'source_to_cards': {c: [c] for c in EXPECTED}, 'approved_candidate_ids': list(EXPECTED),
               'hold_source_ids': [], 'no_new_card_source_ids': [], 'confirmed_aliases': []}
LEDGER = {'fixture_kind': 'SYNTHETIC_NOT_ACTUAL_PUBLICATION',
    'status': 'ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION', 'publication_scope_sealed': True,
    'manufacturer': {'id': MAKER}, 'series_created': 0, 'generation_calls': 0,
    'items': [{'candidate_id': c, 'id': u, 'published_status_observed': True} for c, u in MAPPING.items()], 'media': {}}
OWNER_HASH = sha(json.dumps([[u, *[EXPECTED[c][k] for k in v.OWNER_FIELDS]] for u, c in sorted((u, c) for c, u in MAPPING.items())],
    ensure_ascii=False, separators=(',', ':')).encode())
OWNER = {'fixture_kind': 'SYNTHETIC_NOT_ACTUAL_OWNER_EVIDENCE', 'actual_browser_authenticated_GET': True,
    'mismatches': [], 'checked_fields': list(v.OWNER_FIELDS), 'exact_fields_checked': 45, 'UUIDs': list(MAPPING.values()),
    'actual_owner_projection_sha256': OWNER_HASH, 'expected_exact_sealed_plan_projection_sha256': OWNER_HASH}

# Verify unbound before setting an explicitly synthetic runtime maker for pure tests.
check('unbound framework refuses before any HTTP helper', v.final_input_gate, True)
check('provisional pre-ICV 3392 binding rejected', lambda: v.configure_actual_binding({
    'schema': 'NG_ROOT_REVIEWED_ACTUAL_CAPTURE_BINDING_V1', 'status': 'ROOT_REVIEWED_ACTUAL_INPUTS_READY',
    'fresh_after_icv': True, 'baseline_sha256': v.PROVISIONAL_BASELINE_SHA256, 'manufacturer_id': MAKER}, '0' * 64), True)
v.MAKER = MAKER
check('synthetic exact45 sources and19 fields accepted', lambda: v.source_scope(PLAN, DISPOSITION, B))
check('TR1029 added as candidate rejected', lambda: v.source_scope(PLAN,
    changed(DISPOSITION, ['source_to_cards'], {**DISPOSITION['source_to_cards'], 'NG-TR1029': ['NG-TR1001']}), B), True)
check('missing original source rejected', lambda: v.source_scope(PLAN,
    changed(DISPOSITION, ['source_to_cards'], {c: r for c, r in DISPOSITION['source_to_cards'].items() if c != 'NG-TR1001'}), B), True)
check('unexpected factual HOLD rejected', lambda: v.source_scope(PLAN, changed(DISPOSITION, ['hold_source_ids'], ['NG-TR1001']), B), True)
check('second/derived source card rejected', lambda: v.source_scope(PLAN,
    changed(DISPOSITION, ['source_to_cards', 'NG-TR1001'], ['NG-TR1001', 'NG-TR1002']), B), True)
check('duplicate candidate rejected', lambda: v.source_scope(changed(PLAN, ['rows'], PLAN['rows'] + PLAN['rows'][:1]), DISPOSITION, B), True)
for field, value in [('article_number', 'TR1001'), ('issue_number', 1), ('release_date', '2017-01-01'),
                     ('series_id', uid('inventedseries')), ('prototype_production_years', '1950'),
                     ('prototype_production_years_source', 'invented'), ('brand_id', uid('unknownbrand')),
                     ('manufacturer_id', uid('wrongmaker')), ('aliases', ['foreign-code']), ('editorial_state', 'draft')]:
    check('unapproved field ' + field + ' rejected', lambda field=field, value=value:
        v.source_scope(changed(PLAN, ['rows', 0, 'fields', field], value), DISPOSITION, B), True)
check('non43 scale rejected', lambda: v.source_scope(PLAN, DISPOSITION,
    changed(B, ['scales', 0, 'denominator'], 50)), True)
check('synthetic45 actual UUID scope accepted', lambda: v.actual_card_scope(LEDGER, EXPECTED))
check('missing publication UUID rejected', lambda: v.actual_card_scope(changed(LEDGER, ['items'], LEDGER['items'][:-1]), EXPECTED), True)
check('duplicate publication UUID rejected', lambda: v.actual_card_scope(changed(LEDGER, ['items', 1, 'id'], LEDGER['items'][0]['id']), EXPECTED), True)
check('generation calls rejected', lambda: v.actual_card_scope(changed(LEDGER, ['generation_calls'], 1), EXPECTED), True)
check('unpublished UUID rejected', lambda: v.actual_card_scope(changed(LEDGER, ['items', 0, 'published_status_observed'], False), EXPECTED), True)
check('synthetic Owner19 independently reconstructed accepted', lambda: v.owner_scope(OWNER, EXPECTED, MAPPING))
check('changed Owner hash rejected', lambda: v.owner_scope(changed(OWNER, ['actual_owner_projection_sha256'], '0' * 64), EXPECTED, MAPPING), True)
check('wrong Owner field coverage rejected', lambda: v.owner_scope(changed(OWNER, ['checked_fields'], list(v.OWNER_FIELDS[:-1])), EXPECTED, MAPPING), True)
check('explicit empty media accepted', lambda: v.media_scope([], {}, MAPPING, B, {}))
check('unplanned nonempty actual media rejected', lambda: v.media_scope([], {'NG-TR1007': {}}, MAPPING, B, {}), True)
check('old complete item projection accepted', lambda: v.preserve_old_items(B, B['items'], [], 'en'))
check('old timestamp collateral change rejected', lambda: v.preserve_old_items(B, changed(B['items'], [0, 'updated_at'], 'changed'), [], 'en'), True)
check('old media collateral change rejected', lambda: v.preserve_old_items(B, changed(B['items'], [0, 'primary_image', 'media_id'], uid('changedmedia')), [], 'en'), True)
check('old series exact metadata accepted', lambda: v.preserve_old_series(B['series_en'], B['series_en']))
check('old series owner change rejected', lambda: v.preserve_old_series(B['series_en'], changed(B['series_en'], [0, 'manufacturer_id'], MAKER)), True)
check('generic maker union distinct from known census accepted', lambda: v.generic_maker_scope(B, B['generic_manufacturer_listing'] + [{'id': MAKER}]))
check('generic unrelated new manufacturer rejected', lambda: v.generic_maker_scope(B, B['generic_manufacturer_listing'] + [{'id': MAKER}, {'id': uid('unrelated')}]), True)


class MemoryBackend:
    def __init__(self, ctx, options):
        self.ctx, self.options, self.calls, self.image_calls = ctx, options, [], []
        self.gallery = pixels((960, 640), 'WEBP')
        self.detail = pixels((1535 if options.get('bad_detail') else 1536, 1024), 'WEBP')
        self.logo = pixels((960, 640), 'WEBP', transparent=True)
        self.rows = {loc: [item_raw(i, loc) for i in range(106)] + [item_raw(0, loc, c) for c in EXPECTED] for loc in ('ru', 'en')}
        for locale, rows in self.rows.items():
            for c, actual in ctx['ledger']['media'].items():
                next(r for r in rows if r['id'] == MAPPING[c])['primary_image'] = {
                    **image_projection(actual['media_id']), 'url': 'fixture://gallery/' + MAPPING[c]}
            if options.get('old_change'):
                rows[0]['updated_at'] = 'UNAPPROVED'
            if options.get('new_name_change'):
                rows[-1]['name'] = 'wrong title'

    def fetch(self, url, *, label, locale='en'):
        self.calls.append((urlsplit(url).path, locale))
        if url.startswith('fixture://'):
            self.image_calls.append(url)
            raw = self.logo if url == 'fixture://logo' else self.detail if url.startswith('fixture://detail/') else self.gallery
            content_type = 'image/webp'
        else:
            assert url.startswith(h.API + '/'), 'UNMOCKED REQUEST FORBIDDEN'
            parsed = urlsplit(url[len(h.API):]); path, q = parsed.path, parse_qs(parsed.query)
            if path.startswith('/items/'):
                obj = copy.deepcopy(next(r for r in self.rows[locale] if r['id'] == path.split('/')[-1]))
                if obj['primary_image']:
                    obj['primary_image'].update(url='fixture://detail/' + obj['id'], width=1536, height=1024)
            elif path.startswith('/manufacturers/'):
                maker = path.split('/')[-1]
                if maker == MAKER:
                    f = {'id': maker, 'name': meta['display_name_' + locale], 'display_name': meta['display_name_' + locale],
                         'description': meta['description_' + locale], 'created_at': 'FIXTURE_CREATED', 'updated_at': 'FIXTURE_UPDATED',
                         'logo_source_url': None, 'logo_attribution': None, 'item_count': 0, 'series_count': 0,
                         'is_catalogue_placeholder': False, 'logo_url': 'fixture://logo'}
                    obj = {'manufacturer': f, 'item_count': 45, 'series': []}
                else:
                    before = next(r for r in B['manufacturer_details_ru_en'] if r['locale'] == locale and r['manufacturer']['id'] == maker)
                    f = copy.deepcopy(before['manufacturer']); f['logo_url'] = None; f.pop('public_logo_present')
                    obj = {'manufacturer': f, 'item_count': before['item_count'], 'series': [r for r in B['series_' + locale] if r['manufacturer_id'] == maker]}
            else:
                if path == '/items':
                    rows = copy.deepcopy(self.rows[locale])
                    if 'q' in q:
                        rows = [r for r in rows if r['manufacturer']['id'] == MAKER and r['name'] == q['q'][0]]
                        if self.options.get('wrong_gallery'):
                            rows[0]['primary_image']['media_id'] = uid('WRONG-GALLERY')
                elif path == '/series':
                    rows = copy.deepcopy(B['series_' + locale])
                    if self.options.get('old_series_change'):
                        rows[0]['manufacturer_id'] = MAKER
                elif path in ('/brands', '/scales'):
                    rows = copy.deepcopy(B[path[1:]])
                elif path == '/manufacturers':
                    rows = copy.deepcopy(B['generic_manufacturer_listing']) + [{'id': MAKER}]
                else:
                    raise AssertionError('UNMOCKED API PATH: ' + path)
                page, size = int(q.get('page', ['1'])[0]), int(q.get('page_size', ['100'])[0])
                obj = {'total': len(rows), 'page': page, 'items': rows[(page - 1) * size:page * size]}
            raw, content_type = json.dumps(obj, ensure_ascii=False).encode(), 'application/json'
        return raw, {'offline_fixture': True, 'http_status': 200, 'bytes': len(raw), 'content_type': content_type,
                     'sha256': sha(raw), 'authenticated': False, 'signed_url_persisted': False}


def write_doc(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def full_pipeline(media_count=0, **options):
    with tempfile.TemporaryDirectory(prefix='NG-EXPLICIT-SYNTHETIC-OFFLINE-') as directory:
        tw = Path(directory)
        intake = read(W / 'input-integrity.json')
        # Copy factual text and source photographs only to local deleted fixture
        # storage. They never enter transport output or generated asset inputs.
        for row in intake['members']:
            name = 'research-input/' + row['path']
            target = tw / name; target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((W / name).read_bytes())
        for row in source45['rows']:
            e = row['current_factual_evidence']
            names = [e['source_html_path']] + [p['path'] for p in e['selected_factual_photos']]
            for name in names:
                target = tw / name; target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((W / name).read_bytes())
        for script in ('verify_public_result.py', 'capture_and_verify_public.py', 'test_final_guards_offline.py'):
            (tw / script).write_bytes((W / script).read_bytes())
        approved, actual, adoptions, trace = [], {}, {}, []
        for ordinal, c in enumerate(MEDIA_IDS[:media_count]):
            donor = B['items'][ordinal]
            source_media = donor['primary_image']['media_id']
            native = pixels((1536, 1024), 'PNG', colour=(20 + ordinal, 40, 60))
            native_path = tw / ('SYNTHETIC-NOT-A-CATALOGUE-ASSET-' + str(ordinal) + '.png')
            native_path.write_bytes(native)
            p = {'candidate_id': c, 'target_actual_uuid': MAPPING[c], 'source_item_id': donor['id'],
                 'source_media_id': source_media, 'source_original_sha256': sha(native), 'upload_path': str(native_path),
                 'content_kind': 'prototype_illustration', 'prototype_granularity': 'base_vehicle',
                 'rights_basis': 'generated', 'new_generation_allowed': False}
            rec = {'target_item_id': MAPPING[c], 'media_id': uid('NEW-MEDIA-' + str(ordinal)), 'source_item_id': donor['id'],
                   'source_media_id': source_media, 'original_sha256': sha(native), 'published_status_observed': True,
                   'actual_owner_original_sha_witness': not options.get('missing_witness')}
            proof_object = {'fixture_kind': 'SYNTHETIC_NOT_ACTUAL_RETAINED_METADATA', 'media_id': source_media,
                'target_item_id': donor['id'], 'original_sha256': sha(native), 'state': 'draft' if options.get('draft_proof') else 'published',
                'actual_owner_original_sha_witness': True}
            proof_path = tw / ('SYNTHETIC-METADATA-' + str(ordinal) + '.json')
            write_doc(proof_path, {'rows': [proof_object]})
            proof = {'file': str(proof_path), 'file_sha256': sha(proof_path.read_bytes()), 'pointer': '/rows/0',
                     'fields': {'media_id': source_media, 'original_sha256': 'wrong' if options.get('synthetic_proof_field') else sha(native)}}
            if options.get('bad_pointer'):
                proof['pointer'] = '/rows/1'
            trace.append({'source_item_id': donor['id'], 'source_media_id': source_media,
                'canonical_native': {'path': str(native_path), 'sha256': sha(native)}, 'historical_metadata_evidence': [proof]})
            approved.append(p); actual[c] = rec
            adoptions[c] = {'accepted': True, **{k: p[k] for k in ('source_item_id', 'source_media_id', 'source_original_sha256')}}
        logo_native = tw / 'SYNTHETIC-LOGO.png'
        logo_native.write_bytes(pixels((1536, 1024), 'PNG', transparent=True))
        logo_webp = pixels((960, 640), 'WEBP', transparent=True)
        logo = {'locale_file': 'ru', 'source_file': str(logo_native), 'source_sha256': sha(logo_native.read_bytes()),
                'expected_logo_dimensions': [960, 640], 'expected_logo_sha256': sha(logo_webp), 'expected_logo_byte_size': len(logo_webp)}
        logo_owner = {'state': 'succeeded', 'actual_owner_original_sha_verified': True, 'target_id': MAKER, 'target_kind': 'manufacturer',
            'actual_owner_original_sha256': logo['source_sha256'], 'operation_id': uid('LOGO-OP'), 'logo_id': uid('LOGO'),
            'history_version_count': 1, 'filechooser_setFiles_calls': 1, 'save_activate_clicks': 1}
        docs = {'preflight-public-catalogue.json': B, 'manufacturer-plan.json': meta,
            'sealed-final-fields.json': {'status': PLAN['status'], 'items': PLAN['rows']},
            'root-final-source-disposition.json': DISPOSITION, 'owner-final-readback.json': OWNER,
            'approved-existing-image-plan.json': {'rows': approved}, 'root-media-visual-adoptions.json': {'adoptions': adoptions},
            'existing-native-source-trace-final.json': {'rows': trace},
            'own-logos-and-names-preflight.json': {'selected_shared_source': 'ru', 'source_assets': [logo]},
            'logo-actual-owner-activation.json': logo_owner, 'logo-actual-public-ru-en.json': {'fixture_kind': 'SYNTHETIC'},
            'input-integrity.json': intake, 'structural-validation.json': read(W / 'structural-validation.json'),
            'source45-finite-factual-review.json': source45,
            'root-provisional-four-media-physical-adoptions.json': {'adoptions': {c: {
                'accepted_physical_pair': True, 'root_FULL_native_and_target_viewed': True,
                **{k: p[k] for k in ('source_item_id', 'source_media_id', 'source_original_sha256')}} for c, p in zip(MEDIA_IDS, approved)}},
            'existing-media-audit-final.json': {'approved_candidate_ids': sorted(actual),
                'gap_candidate_ids': sorted(set(MAPPING) - set(actual)), 'generation_calls': 0}}
        for name, document in docs.items():
            write_doc(tw / name, document)
        fl = copy.deepcopy(LEDGER)
        fl['logo'], fl['media'] = logo_owner, {} if options.get('partial_media') else actual
        names = a.MANDATORY | {'research-input/' + r['path'] for r in intake['members']}
        fl['final_verification_inputs'] = {name: sha((tw / name).read_bytes()) for name in sorted(names)}
        write_doc(tw / 'ledger-for-final-verification.json', fl)
        if options.get('changed_pin'):
            (tw / 'sealed-final-fields.json').write_text('changed after frozen pin')
        if options.get('bad_original') and approved:
            Path(approved[0]['upload_path']).write_bytes(b'not the original anymore')
        ctx = a.load_local_inputs(tw, v, mock_only=True)
        if options.get('binding_check'):
            # Entire receipt chain is an explicitly synthetic local fixture.
            # It tests stale-PASS refusal, not an actual publication approval.
            guards = {'status': 'PASS', 'final_actual_inputs_bound': True, 'tests_passed': 1,
                'tests': [{'name': 'SYNTHETIC guard only', 'status': 'PASS_ACCEPTED'}],
                'http_requests': 0, 'production_mutations': 0, 'mock_media_counts_covered': [0, 1, 2, 3, 4],
                'input_sha256': {name: ctx['pins'][name] for name in ('verify_public_result.py', 'capture_and_verify_public.py', 'test_final_guards_offline.py')}}
            local = {'status': 'PASS_ACTUAL_FROZEN_INPUTS_NO_NETWORK', 'actual_new_target_UUIDs': 45,
                'actual_published_media_bindings': media_count, 'distinct_native_originals': media_count,
                'http_requests': 0, 'production_mutations': 0, 'owner19_projection_sha256': ctx['owner_sha'],
                'input_sha256': {**ctx['pins'], ctx['snapshot_name']: ctx['snapshot_sha']}}
            if options.get('stale_guard_code'):
                guards['input_sha256']['verify_public_result.py'] = '0' * 64
            if options.get('stale_local_pin'):
                local['input_sha256']['sealed-final-fields.json'] = '0' * 64
            if options.get('wrong_local_media_count'):
                local['actual_published_media_bindings'] = media_count + 1
            write_doc(tw / 'verifier-offline-guards.json', guards)
            write_doc(tw / 'final-local-inputs-verification.json', local)
            binding = {'schema': 'NG_ROOT_REVIEWED_ACTUAL_CAPTURE_BINDING_V1', 'status': 'ROOT_REVIEWED_ACTUAL_INPUTS_READY',
                'fresh_after_icv': True, 'manufacturer_id': MAKER,
                'baseline_sha256': v.PROVISIONAL_BASELINE_SHA256 if options.get('provisional_binding') else ctx['baseline_sha'],
                'frozen_ledger_sha256': ctx['snapshot_sha'], 'framework_sha256': ctx['framework_sha'],
                'verification_code_sha256': '0' * 64 if options.get('wrong_binding_code') else ctx['adapter_sha'],
                'local_receipt_sha256': {name: sha((tw / name).read_bytes()) for name in ('verifier-offline-guards.json', 'final-local-inputs-verification.json')}}
            write_doc(tw / 'final-actual-input-binding.json', binding)
            old_flags = v.FINAL_INPUTS_BOUND, v.FINAL_CAPTURE_IMPLEMENTED, v.FINAL_BINDING_SHA256
            v.FINAL_INPUTS_BOUND = v.FINAL_CAPTURE_IMPLEMENTED = True
            try:
                a.bind_actual_capture(ctx, sha((tw / 'final-actual-input-binding.json').read_bytes()))
            finally:
                v.FINAL_INPUTS_BOUND, v.FINAL_CAPTURE_IMPLEMENTED, v.FINAL_BINDING_SHA256 = old_flags
        fake = MemoryBackend(ctx, options)
        old_fetch, old_urlopen = h.fetch_bytes, h.urlopen
        h.fetch_bytes = fake.fetch
        h.urlopen = lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError('REAL NETWORK FORBIDDEN'))
        h.is_mock_transport = True
        if options.get('during_snapshot_change'):
            old = fake.fetch
            def changing_fetch(url, **kwargs):
                result = old(url, **kwargs)
                if len(fake.calls) == 1:
                    with (tw / 'ledger-for-final-verification.json').open('a') as stream:
                        stream.write('\n')
                return result
            h.fetch_bytes = changing_fetch
        try:
            result = a.capture_scope(ctx, h, mock_only=True)
            assert result['status'] == 'PASS_PUBLIC_SCOPE_MOCK_ONLY' and result['mock_transport_only'] is True
            assert result['verified_published_items'] == 45 and result['new_illustrated_items'] == media_count
            assert result['new_unillustrated_items'] == 45 - media_count
            assert len(result['detail_checks']) == 90 and len(result['logo_checks']) == 2
            assert sum(r['image_bodies'] is not None for r in result['detail_checks']) == 2 * media_count
            assert sum(len([r[k] for k in ('gallery', 'detail')]) for r in (x['image_bodies'] for x in result['detail_checks'] if x['image_bodies'])) == 4 * media_count
            assert len(fake.image_calls) == 2 + 4 * media_count
            assert not (tw / 'final-public-verification-actual.json').exists(), 'Mocks cannot write actual public proof'
            assert not any('fixture://' in json.dumps(receipt) for receipt in result['request_receipts']), 'URL leakage in receipts'
            return result
        finally:
            h.fetch_bytes, h.urlopen = old_fetch, old_urlopen
            h.is_mock_transport = False


for n in range(5):
    check('full terminal memory transport with explicit M=' + str(n) + ', real paging and WebP decoding', lambda n=n: full_pipeline(n))
check('synthetic local external-binding chain accepted without HTTP', lambda: full_pipeline(4, binding_check=True))
for label, n, options in [
    ('stale offline guard code pin', 0, {'binding_check': True, 'stale_guard_code': True}),
    ('stale frozen local input pin', 0, {'binding_check': True, 'stale_local_pin': True}),
    ('wrong local receipt media count', 1, {'binding_check': True, 'wrong_local_media_count': True}),
    ('provisional pre-ICV baseline binding', 0, {'binding_check': True, 'provisional_binding': True}),
    ('wrong external binding runtime code hash', 0, {'binding_check': True, 'wrong_binding_code': True}),
    ('invalid retained metadata pointer', 1, {'bad_pointer': True}),
    ('partial planned/actual media', 1, {'partial_media': True}),
    ('missing Owner original witness', 1, {'missing_witness': True}),
    ('draft retained metadata', 1, {'draft_proof': True}),
    ('synthetic historical field rename', 1, {'synthetic_proof_field': True}),
    ('changed frozen input', 0, {'changed_pin': True}),
    ('changed original PNG bytes', 1, {'bad_original': True}),
    ('old timestamp collateral mutation', 0, {'old_change': True}),
    ('old series collateral mutation', 0, {'old_series_change': True}),
    ('wrong new bilingual public title', 0, {'new_name_change': True}),
    ('wrong freshly refreshed gallery media UUID', 1, {'wrong_gallery': True}),
    ('wrong decoded detail WebP dimensions', 1, {'bad_detail': True}),
    ('frozen ledger changes during capture', 0, {'during_snapshot_change': True}),
]:
    check('full terminal rejects ' + label, lambda n=n, options=options: full_pipeline(n, **options), True)

provisional_body = read(W / 'provisional-media-body-review-and-proposals.json')
provisional_trace = read(W / 'provisional-native-source-trace.json')
provisional_rows = [{**r, 'upload_path': r['source_png_path']} for r in provisional_body['rows']
    if r['proposal_status'] == 'PROPOSE_BASE_VEHICLE_PENDING_ROOT_FULL_ADOPTION']
assert len(provisional_rows) == 4
check('four factual retained native PNGs + literal real historical pointer shapes, no target-publication claim',
    lambda: v.native_original_scope(provisional_rows, provisional_trace['rows']))

# This script is imported nowhere by the adapter. Actual mode runs only after
# root has enabled flags and frozen actual files; its receipt is then externally
# bound by final-actual-input-binding.json (no self-referential input hash).
parser = argparse.ArgumentParser()
parser.add_argument('--require-actual-inputs', action='store_true')
args = parser.parse_args()
actual_bound = False
if args.require_actual_inputs:
    actual_v = a.load_framework(W)
    assert actual_v.FINAL_INPUTS_BOUND is True and actual_v.FINAL_CAPTURE_IMPLEMENTED is True
    ctx = a.load_local_inputs(W, actual_v)
    actual = {'schema': 'NG_FROZEN_ACTUAL_LOCAL_INPUTS_V1', 'status': 'PASS_ACTUAL_FROZEN_INPUTS_NO_NETWORK',
        'at_utc': datetime.now(timezone.utc).isoformat(), 'actual_new_target_UUIDs': 45,
        'actual_published_media_bindings': len(ctx['approved']),
        'distinct_native_originals': len({p['source_original_sha256'] for p in ctx['approved']}),
        'input_sha256': {**ctx['pins'], ctx['snapshot_name']: ctx['snapshot_sha']}, 'http_requests': 0,
        'owner19_projection_sha256': ctx['owner_sha'], 'production_mutations': 0}
    write_doc(W / 'final-local-inputs-verification.json', actual)
    check('ACTUAL frozen local45 Owner19/0..4media/native/originalsource checks without HTTP', lambda: None)
    actual_bound = True
receipt = {'schema': 'NG_PURE_AND_TERMINAL_OFFLINE_GUARDS_V1', 'status': 'PASS',
    'at_utc': datetime.now(timezone.utc).isoformat(), 'tests_passed': len(checks), 'tests': checks,
    'final_actual_inputs_bound': actual_bound, 'http_requests': 0, 'production_mutations': 0,
    'ordinary_fixture_publication_is_synthetic': True, 'mock_media_counts_covered': list(range(5)),
    'input_sha256': {name: sha((W / name).read_bytes()) for name in
        ('verify_public_result.py', 'capture_and_verify_public.py', 'test_final_guards_offline.py',
         'field-review-proposal45-unbound.json', 'source45-finite-factual-review.json')},
    'mock_receipt_is_not_actual_owner_or_public_proof': True}
write_doc(W / 'verifier-offline-guards.json', receipt)
print(json.dumps({'status': 'PASS', 'tests_passed': len(checks), 'http_requests': 0,
    'final_actual_inputs_bound': actual_bound, 'receipt_sha256': sha((W / 'verifier-offline-guards.json').read_bytes())}))
