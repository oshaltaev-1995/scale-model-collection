#!/usr/bin/env python3
"""Root-bound final read-only anonymous verification of five new catalogues.
No network on import or --help. Root must review and enable the sole gate,
then supply final external binding and frozen ledger hashes. No PASS is
written without actual Owner19, source dispositions, all5 logos and media.
Public item descriptions/order/editorial fields are not exposed: Owner19
is the distinct witness, not an anonymous19-field claim.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from io import BytesIO
import hashlib
import json
from pathlib import Path
import re
from uuid import UUID
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener
from PIL import Image

FINAL_INPUTS_BOUND = True
WORK = Path(__file__).resolve().parents[2]
REPO = WORK.parents[1]
API = "https://omaverstas.com/api/v1/catalogue"
DATASETS = ("companion", "sarlab", "finoko", "elektropribor", "miniclassic")
BASELINE_SHA = "c80ac90596ed521c68ff5cf72d2ac18c07c56c9af79aff346e58a28e0a9e48f5"
MAX_BYTES = 20 * 1024 * 1024
SHA_RE = re.compile(r"[0-9a-f]{64}")
OWNER_FIELDS = ("manufacturer_id", "name", "display_name_ru", "display_name_en", "description_ru", "description_en", "brand_id", "scale_id", "series_id", "article_number", "issue_number", "prototype_model", "colour_name", "prototype_production_years", "prototype_production_years_source", "release_date", "aliases", "display_order", "editorial_state")
IMAGE_FIELDS = ("media_id", "media_type", "width", "height", "view_type", "content_kind", "prototype_granularity", "alt_text", "attribution_required", "public_attribution")
MEDIA_TERMINAL = {"OWNER_UI_PUBLISHED_SHA_EXACT", "OWNER_UI_PUBLISHED_PUBLIC_RU_LOADED", "OWNER_UI_PUBLISHED_VISIBLE_NATIVE_SHA_EXACT"}
GENUINE_WEBP = {
    'sha256': '918576c53d95093f6a73e3ab5cfad3230310bd712636e0569f852e765d6aa0b1',
    'source_item_id': '4b1d1de8-debc-4a69-8749-f820975648cf',
    'source_media_id': 'c03621f3-f86a-5998-86fa-6e77e7590560',
    'proof_sha256': 'd7cd13698c938843abbd2a4dd56fa400624792836ee5048e3dedd5ed6e19b7b8',
    'proof_pointer': '/special_series/19',
}
DRAFT_PREDECESSOR_SHA = "fe9a58c9c28768ec65ce9742f8b7cc5e799a5ced8cf7c00651017a1d64360e08"

class VerificationFailure(RuntimeError):
    pass

def require(ok, label):
    if not ok:
        raise VerificationFailure(label)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def now():
    return datetime.now(timezone.utc).isoformat()

def read_json(path):
    return json.loads(path.read_bytes())

def file_pin(path, expected, pins):
    path = Path(path).resolve()
    require(isinstance(expected, str) and SHA_RE.fullmatch(expected), "Invalid input SHA")
    require(sha(path.read_bytes()) == expected, "Pinned local input changed: " + path.name)
    require(str(path) not in pins or pins[str(path)] == expected, "Conflicting pin for same input")
    pins[str(path)] = expected
    return read_json(path)

def pointer(doc, value):
    require(value == "" or value.startswith("/"), "Invalid literal JSON pointer")
    for token in ([] if value == "" else value[1:].split("/")):
        token = token.replace("~1", "/").replace("~0", "~")
        doc = doc[int(token)] if isinstance(doc, list) else doc[token]
    return doc

def projection(row):
    result = {k: row[k] for k in ("id", "name", "article_number", "issue_number", "prototype_model",
              "prototype_production_years", "colour_name", "release_date", "created_at", "updated_at",
              "merged_into_id", "merged_at")}
    result.update(manufacturer_id=row["manufacturer"]["id"],
                  manufacturer_name=row["manufacturer"]["name"], aliases=sorted(row["aliases"]))
    for key, fields in (("brand", ("id", "name")), ("scale", ("id", "denominator", "display_name")),
                        ("series", ("id", "manufacturer_id", "name")), ("primary_image", IMAGE_FIELDS)):
        result[key] = {f: row[key].get(f) for f in fields} if row[key] else None
    return result

def binary_pin(path, expected, pins):
    path = Path(path).resolve()
    require(isinstance(expected, str) and SHA_RE.fullmatch(expected), "Invalid binary SHA")
    require(sha(path.read_bytes()) == expected, "Local byte identity differs: " + path.name)
    require(str(path) not in pins or pins[str(path)] == expected, "Conflicting binary input pin")
    pins[str(path)] = expected
    return path

def fetch(url, label, locale, recoveries):
    """Fresh anonymous opener; no cookies, credentials, URL/grant persistence or POST."""
    parsed = urlsplit(url)
    require(parsed.scheme == "https" and not parsed.username and not parsed.password, "HTTPS anonymous URL required")
    for attempt in range(1, 4):
        try:
            request = Request(url, method="GET", headers={"Accept": "application/json,image/webp;q=0.9,*/*;q=0.5",
                "X-OMA-Locale": locale, "Cache-Control": "no-cache", "User-Agent": "OMA-Authorised-Five-Catalogues-Final-Readback/1.0"})
            with build_opener().open(request, timeout=30) as response:
                raw = response.read(MAX_BYTES + 1)
                code = response.status
                content = response.headers.get("Content-Type", "").split(";", 1)[0]
        except HTTPError as error:
            raise VerificationFailure(label + ": HTTP " + str(error.code)) from None
        except (URLError, TimeoutError, OSError):
            recoveries.append({"label": label, "locale": locale, "failed_attempt": attempt})
            if attempt < 3:
                continue
            raise VerificationFailure(label + ": transport failed; URL omitted") from None
        require(code == 200 and len(raw) <= MAX_BYTES, label + ": HTTP status/size failure")
        return raw, {"label": label, "locale": locale, "at_utc": now(), "status": code,
                     "bytes": len(raw), "content_type": content, "sha256": sha(raw), "authenticated": False}

def get_json(path, locale, params, recoveries):
    url = API + path + ("?" + urlencode(params) if params else "")
    raw, receipt = fetch(url, "Catalogue " + path, locale, recoveries)
    require(receipt["content_type"] == "application/json", "Public JSON MIME differs")
    try:
        return json.loads(raw), receipt
    except ValueError:
        raise VerificationFailure("Public JSON decode failure") from None

def image_body(url, label, locale, dimensions, recoveries):
    raw, receipt = fetch(url, label, locale, recoveries)
    require(receipt["content_type"] == "image/webp", label + ": WebP MIME required")
    try:
        with Image.open(BytesIO(raw)) as image:
            image.load()
            require(image.format == "WEBP" and list(image.size) == dimensions
                    and image.convert("RGBA").getchannel("A").getextrema() == (255, 255), label + ": WebP pixel gate")
            require(not image.getexif() and not image.info.get("exif") and not image.info.get("xmp")
                    and not image.info.get("XML:com.adobe.xmp"), label + ": Public metadata gate")
            receipt.update(decoded_format=image.format, dimensions=list(image.size), mode=image.mode, opaque=True,
                           no_exif=True, no_xmp=True, metadata_keys=sorted(image.info))
    except (ValueError, OSError):
        raise VerificationFailure(label + ": Body decode failed; URL omitted") from None
    return receipt

def local_path(value):
    p = Path(value)
    if p.is_absolute(): return p
    return (REPO if p.parts and p.parts[0] in {'work', 'artifacts', 'backend', 'docs'} else WORK) / p


def ref(doc, pins):
    return file_pin(local_path(doc['path']), doc['sha256'], pins)


def canonical_hash(rows):
    return sha(json.dumps(rows, ensure_ascii=False, separators=(',', ':')).encode())


def uuid(value):
    require(str(UUID(value)) == value, 'Noncanonical UUID')
    return value


def lineage(op, accepted, baseline, pins):
    """Literal pinned proof, including empty RFC6901 root pointers. No synthetic aliases."""
    before = baseline[op['source_item_id']]
    require(before['primary_image']['media_id'] == op['source_media_id'], 'Donor is not exact current baseline media')
    digest = op['original_sha256']
    native = local_path(op['native_path'])
    require(accepted['canonical_native']['sha256'] == digest == op['native_sha256'] == op['actual_owner_original_sha256'], 'Actual upload/native/Owner original SHA identity differs')
    binary_pin(native, digest, pins)
    binary_pin(local_path(accepted['canonical_native']['path']), digest, pins)
    with Image.open(native) as im:
        im.load()
        format_allowed = im.format == 'PNG'
        if im.format == 'WEBP':
            format_allowed = digest == GENUINE_WEBP['sha256'] and op['source_item_id'] == GENUINE_WEBP['source_item_id'] and op['source_media_id'] == GENUINE_WEBP['source_media_id']
            require(native.read_bytes()[:16].startswith(b'RIFF') and native.read_bytes()[8:16] == b'WEBPVP8L', 'Genuine registered WebP must remain its exact lossless original bytes')
        require(format_allowed and im.size == (1536, 1024) and im.convert('RGBA').getchannel('A').getextrema() == (255, 255), 'Retained native format/size/opacity gate')
        technical = {'format': im.format, 'dimensions': list(im.size), 'opaque': True, 'sha256': digest, 'explicit_original_WEBP_exception': im.format == 'WEBP'}
        require(not im.getexif() and not im.info.get('exif') and not im.info.get('xmp'), 'Native EXIF/XMP forbidden')
    proofs = accepted['historical_metadata_evidence']
    require(isinstance(proofs, list) and proofs, 'Actual literal native lineage required')
    for proof in proofs:
        data = ref({'path': proof['file'], 'sha256': proof['file_sha256']}, pins)
        obj = pointer(data, proof['pointer'])
        if 'literal_object' in proof:
            require(proof.get('proof_kind') is None and digest == GENUINE_WEBP['sha256'] and op['source_item_id'] == GENUINE_WEBP['source_item_id'] and op['source_media_id'] == GENUINE_WEBP['source_media_id'] and proof['file_sha256'] == GENUINE_WEBP['proof_sha256'] and proof['pointer'] == GENUINE_WEBP['proof_pointer'], 'Literal retained-special-original exception is not allowlisted')
            require(obj == proof['literal_object'], 'Retained original literal object changed')
            require(obj['item_id'] == op['source_item_id'] and obj['public_media_id'] == op['source_media_id'] and obj['source_sha256'] == digest and obj['file_format'] == 'WEBP' and obj['mime_type'] == 'image/webp' and obj['file_size'] == native.stat().st_size and obj['technical_raster_ok'] is True, 'Genuine WebP literal source/media/original identity mismatch')
            raster = obj['raster_contract']; require(raster['width'] == 1536 and raster['height'] == 1024 and raster['exact_canvas'] is True and raster['opaque_canvas'] is True, 'Historical original raster gate')
            for key, size in [('list_derivative', [960, 640]), ('detail_derivative', [1536, 1024])]:
                derivative = obj[key]; require(derivative['media_id'] == op['source_media_id'] and derivative['size'] == size and derivative['mime'] == 'image/webp', 'Historical derivative binding differs from original identity')
            continue
        f = proof.get('fields', proof.get('literal_fields'))
        require(isinstance(f, dict) and bool(f), 'Literal proof field declaration missing')
        require(not ('fields' in proof and 'literal_fields' in proof) or proof['fields'] == proof['literal_fields'], 'Conflicting literal field declarations')
        require(all(k in obj and obj[k] == v for k, v in f.items()), 'Proof fields must be literal, no synthetic aliases')
        kind = proof.get('proof_kind')
        if kind is None:
            require(f['id'] == op['source_media_id'] and (f.get('catalogue_item_id') or f.get('original_target')) == op['source_item_id'] and f['sha256'] == digest, 'Raw lineage source/media/SHA mismatch')
            require(f['rights_basis'] == 'generated' and f['rights_confirmed'] is True and f['processing_status'] == 'approved' and f['original_registered'] is True, 'Raw lineage rights/state gate')
            require(all(k in f and f[k] is None for k in ('hidden_at', 'withdrawn_at', 'objects_deleted_at')), 'Raw lineage must be active')
        elif kind == 'RETAINED_COMPLETED_OWNER_UI_ORIGINAL_SHA_WITNESS_TO_CURRENT_MEDIA_UUID':
            require(f['target_item_id'] == op['source_item_id'] and f['media_id'] == op['source_media_id'] and f['original_sha256'] == digest and f['state'] == 'published' and f['witness'] is True, 'Owner lineage literal source/media/SHA/state mismatch')
        elif kind == 'HISTORICAL_GUARDED_FACTORY_PUBLISHED_EVENT_MASTER_SHA_TO_CURRENT_MEDIA_UUID':
            require(f['item_id'] == op['source_item_id'] and f['published_event_media_id'] == op['source_media_id'] and f['master_sha256'] == digest, 'Published event literal identity mismatch')
            require(f['event_type'] == 'published' and f['current_step'] == 'completed' and f['quick_status'] == 'published' and f['processing_status'] == 'approved', 'Published event must be terminal')
        else:
            require(False, 'Unknown native proof kind')
    return technical


def local_inputs(binding_path, binding_sha, ledger_path, ledger_sha):
    """Pure local reads. A missing actual input always refuses before any GET."""
    pins = {str(Path(__file__).resolve()): sha(Path(__file__).read_bytes())}
    cfg = file_pin(binding_path, binding_sha, pins)
    require(cfg['ready_for_final_http'] is True and set(cfg['datasets']) == set(DATASETS), 'All five final datasets must be sealed')
    ledger = file_pin(ledger_path, ledger_sha, pins)
    require(ledger['status'] == 'ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION', 'Final frozen pending-verification state required')
    require(ledger['baseline_sha256'] == BASELINE_SHA and ledger['production_method'] == 'ordinary authenticated Owner UI only', 'Wrong baseline or production method')
    require(ledger['new_image_generation_calls'] == ledger['existing_items_changed'] == ledger['existing_images_replaced'] == ledger['merges'] == ledger['deletions'] == ledger['deployments'] == 0, 'Unexpected mutation/generation scope')
    baseline = ref(cfg['baseline'], pins)
    require(cfg['baseline']['sha256'] == BASELINE_SHA and baseline['total'] == len(baseline['items']) == len(baseline['items_ru']), 'Actual baseline pin/count differs')
    before = {r['id']: r for r in baseline['items']}
    require(len(before) == len(baseline['items']) and set(before) == {r['id'] for r in baseline['items_ru']}, 'Baseline UUID/locale coverage')
    require(sum(bool(r['primary_image']) for r in before.values()) == baseline['primary_media_count'], 'Baseline primary-reference arithmetic')
    contract = ref(cfg['root_work_contract'], pins)
    require(cfg['root_work_contract']['sha256'] == ledger['root_work_contract_sha256'] and contract['order'] == list(DATASETS) and contract['new_image_generation'] == 0, 'Root authority contract differs')
    for input_ref in cfg['additional_input_pins']:
        if input_ref.get('kind') == 'binary':
            binary_pin(local_path(input_ref['path']), input_ref['sha256'], pins)
        else:
            ref(input_ref, pins)
    require(set(ledger['manufacturers']) == set(ledger['logos']) == set(DATASETS), 'Actual five maker/logo records required')
    maker_ids = {m['manufacturer_id'] for m in ledger['manufacturers'].values()}
    old_makers = {r['manufacturer_id'] for r in baseline['items']} | {r['id'] for r in baseline['references']['manufacturers_ru']}
    require(len(maker_ids) == 5 and not maker_ids & old_makers, 'Five genuinely new distinct maker UUIDs required')
    items = ledger['items']
    require(isinstance(items, dict) and items and len({x['item_id'] for x in items.values()}) == len(items), 'Actual new item UUIDs missing or duplicated')
    fields, by_uuid, dataset_cids = {}, {}, {}
    for cid, row in items.items():
        uid = uuid(row['item_id']); dataset = row['dataset']
        require(uid not in before and dataset in DATASETS and row['candidate_id'] == cid, 'Existing/wrong-scope new UUID')
        f = row['expected_fields']; require(set(f) == set(OWNER_FIELDS), 'Exact nineteen sealed Owner fields required')
        require(row['status'] == 'OWNER_UI_CREATED_PUBLISHED_EXACT_FORM_READBACK' and row['actual_owner_form_values_equal_to_sealed'] is True, 'Actual published Owner form receipt required')
        adopted = ref({'path': row['source_adoption_path'], 'sha256': row['source_adoption_sha256']}, pins)
        matches = [x['catalogue_fields'] for x in adopted['fields'] if x['candidate_id'] == cid]
        require(len(matches) == 1 and matches[0] == f, 'Actual fields differ from independently pinned root adoption')
        require(f['manufacturer_id'] == ledger['manufacturers'][dataset]['manufacturer_id'] and f['series_id'] is None and f['editorial_state'] == 'published' and f['display_order'] == 0, 'Typed field/manufacturer/state scope')
        require(f['brand_id'] is None or f['brand_id'] in {b['id'] for b in baseline['references']['brands_ru']}, 'Invented brand UUID')
        require(f['scale_id'] in {b['id'] for b in baseline['references']['scales_ru'] if b['denominator'] == 43}, 'Unapproved scale UUID')
        fields[cid] = f; by_uuid[uid] = cid; dataset_cids.setdefault(dataset, set()).add(cid)
    require(set(dataset_cids) == set(DATASETS), 'Every dataset must have an actually published cohort')
    for dataset, dc in cfg['datasets'].items():
        maker = ledger['manufacturers'][dataset]
        require(uuid(maker['manufacturer_id']) == dc['manufacturer_id'] and maker['status'] == 'OWNER_UI_CREATED_AND_PUBLISHED_FIELDS_READ_BACK', 'Actual maker identity/status differs')
        sd = ref(dc['source_map'], pins)
        require(set(sd['source_to_cards']) == set(dc['source_ids']) and len(dc['source_ids']) == len(set(dc['source_ids'])), 'All literal source IDs require a disposition')
        union = set()
        for source_id, targets in sd['source_to_cards'].items():
            require(isinstance(targets, list) and len(targets) == len(set(targets)), 'Malformed source-to-cards mapping')
            union.update(targets)
        require(union == set(sd['approved_candidate_ids']) == dataset_cids[dataset], 'HOLD/alias/derived source scope differs from actual cards')
        ref(dc['source_factual_review'], pins)
    # The incident's historical expected-only claims are not current field authority.
    repair_ref = cfg['sarlab_repair_adoption']; repair = ref(repair_ref, pins)
    require(repair['status'] == 'ROOT_ADOPTED_FOR_ORDINARY_OWNER_UI_REPAIR_OF_NEW125' and repair['dataset'] == 'sarlab' and len(repair['fields']) == 125, 'Actual SarLab repair adoption required')
    repaired = {r['candidate_id']: r['catalogue_fields'] for r in repair['fields']}
    require(set(repaired) == dataset_cids['sarlab'], 'Repair must cover the exact actual SarLab cohort')
    for cid in repaired:
        row = items[cid]
        require(row['expected_fields'] == repaired[cid] and local_path(row['source_adoption_path']).resolve() == local_path(repair_ref['path']).resolve() and row['source_adoption_sha256'] == repair_ref['sha256'], 'Historical adoption cannot replace current repair fields')
        require(row['repair_complete'] is True and row['actual_owner_selected_manufacturer_label'] == ledger['manufacturers']['sarlab']['display_name_ru'] and row['actual_owner_selected_scale_label'] == '1:43' and row['repair_actual_textboxes_compared'] == 12 and row['immutable_canonical_legacy_prefix_retained'] is True, 'Actual selected maker/scale and readonly canonical repair witness required')
    owner_seen = set(); owner_hashes = []
    for part in cfg['owner_readbacks']:
        cids = part['candidate_ids']; require(cids and len(cids) == len(set(cids)) and not set(cids) & owner_seen and set(cids) <= set(items), 'Owner receipt partitions must be exact and disjoint')
        owner = ref(part['receipt'], pins)
        expected = sorted([{'id': items[c]['item_id'], **{k: fields[c][k] for k in OWNER_FIELDS}} for c in cids], key=lambda r: r['id'])
        digest = canonical_hash(expected)
        require(owner['status'] == 'PASS_ACTUAL_AUTHENTICATED_OWNER19' and owner['actual_browser_authenticated_GET'] is True and owner['actual_normal_browser_addressbar_readonly_GET'] is True and owner['all_published'] is True, 'Actual ordinary browser Owner19 readback required')
        require(owner['checked_fields'] == list(OWNER_FIELDS) and owner['exact_fields_checked'] == len(cids) and owner['mismatches'] == [], 'Owner exact19/count gate')
        require(set(owner['UUIDs']) == {items[c]['item_id'] for c in cids} and len(owner['UUIDs']) == len(cids), 'Owner actual UUID set mismatch')
        require(owner['actual_owner_projection_sha256'] == owner['expected_exact_sealed_plan_projection_sha256'] == digest, 'Owner actual19 typed projection differs')
        owner_seen.update(cids); owner_hashes.append(digest)
    require(owner_seen == set(items), 'Missing final Owner19 cohort')
    # Root accepted envelope is authority; old child per-target proposal statuses remain chronology.
    accepted_media = {}
    for adoption_ref in cfg['accepted_media_adoptions']:
        doc = ref(adoption_ref, pins)
        require(doc['status'] == 'ROOT_ACCEPTED_EXISTING_OWN_NATIVE_BASE_VEHICLE_REUSE' and isinstance(doc['root_visual_scope'], str) and doc['root_visual_scope'], 'Pinned root physical-adoption envelope required')
        require(isinstance(doc['targets'], list) and doc['targets'], 'Empty accepted-adoption envelope')
        for row in doc['targets']:
            cid = row['candidate_id']; require(cid not in accepted_media, 'Duplicate root-adopted media target')
            accepted_media[cid] = {'row': row, 'ref': adoption_ref, 'root_visual_scope': doc['root_visual_scope']}
    media = ledger['media']; require(isinstance(media, dict) and set(media) <= set(items), 'Media targets outside newly published scope')
    require(set(accepted_media) == set(media), 'Accepted media union is not fully executed')
    for cid, bound in accepted_media.items():
        row = bound['row']; op = media[cid]
        require(row['target_actual_uuid'] == op['item_id'] and row['source_item_id'] == op['source_item_id'] and row['source_media_id'] == op['source_media_id'] and row['source_original_sha256'] == op['original_sha256'], 'Root accepted target/donor differs from actual Owner operation')
        require(local_path(op['source_adoption_path']).resolve() == local_path(bound['ref']['path']).resolve() and op['source_adoption_sha256'] == bound['ref']['sha256'], 'Actual operation references a different root adoption')
    require(len({m['media_id'] for m in media.values()}) == len(media), 'Duplicate actual media UUID')
    native_checks = {}
    for cid, op in media.items():
        require(op['candidate_id'] == cid and op['item_id'] == items[cid]['item_id'] and uuid(op['media_id']) not in {r['primary_image']['media_id'] for r in before.values() if r['primary_image']}, 'Actual media UUID/target binding')
        require(op['status'] in MEDIA_TERMINAL and op['actual_owner_original_sha_verified'] is True, 'Actual terminal Owner original witness required')
        require(op['dataset'] == items[cid]['dataset'] and op['image_kind'] == 'illustration' and op['granularity'] == 'base_vehicle', 'Actual UI image kind/granularity/dataset scope')
        require(SHA_RE.fullmatch(op['selection_fingerprint']) and SHA_RE.fullmatch(op['publication_fingerprint']), 'Actual Owner fingerprints required')
        native_checks[cid] = lineage(op, accepted_media[cid]['row'], before, pins)
    logo_adoption = ref(cfg['own_logo_source_adoption'], pins)
    require({r['dataset'] for r in logo_adoption['rows']} == set(DATASETS), 'Five own supplied logo source adoptions required')
    own_logos = {r['dataset']: r for r in logo_adoption['rows']}
    logos = {}
    for dataset in DATASETS:
        op = ledger['logos'][dataset]
        require(op['target_kind'] == 'manufacturer' and op['target_id'] == ledger['manufacturers'][dataset]['manufacturer_id'] and op['state'] == 'succeeded' and op['status'] == 'OWNER_UI_LOGO_ACTIVE_SHA_EXACT' and op['actual_owner_original_sha_verified'] is True and op['rights_confirmed'] is True, 'Actual active own logo witness required')
        own = own_logos[dataset]
        require(own['sha256'] == op['actual_owner_original_sha256'] and own['root_FULL_viewed'] is True and own['decision'] == 'ACCEPT_OWN_USER_SUPPLIED_RU_LOGO_FOR_BOTH_LOCALES', 'Logo Owner SHA differs from adopted own source')
        binary_pin(local_path(own['path']), own['sha256'], pins)
        spec = cfg['datasets'][dataset]['logo_public_reference']
        body = pointer(ref(spec['receipt'], pins), spec['pointer'])
        require(body['status'] == 200 and re.fullmatch('[0-9a-f]{64}', body['sha256']) and body['dimensions'][0] == 960 and body['bytes'] > 0, 'Pinned previous actual public logo body required')
        require(spec['owner_original_sha256'] == op['actual_owner_original_sha256'], 'Logo public reference must bind actual Owner original SHA')
        logos[dataset] = body
    if cfg.get('old_direct_manufacturer_snapshot'):
        ref(cfg['old_direct_manufacturer_snapshot'], pins)
    return {'cfg': cfg, 'ledger': ledger, 'baseline': baseline, 'items': items, 'fields': fields, 'by_uuid': by_uuid, 'media': media, 'logos': logos, 'pins': pins, 'owner_hashes': owner_hashes, 'accepted_media': accepted_media, 'native_checks': native_checks, 'sarlab_repair_adoption': repair_ref}


def paged(path, locale, recoveries, params=None):
    params = params or {}; first, rec = get_json(path, locale, {**params, 'page': 1, 'page_size': 100}, recoveries)
    total = first['total']; require(isinstance(total, int) and 0 <= total < 100000, 'Invalid public total')
    rows, receipts = list(first['items']), [rec]
    for page in range(2, (total + 99) // 100 + 1):
        doc, rec = get_json(path, locale, {**params, 'page': page, 'page_size': 100}, recoveries)
        require(doc['total'] == total and doc['page'] == page, 'Public pagination moved')
        rows.extend(doc['items']); receipts.append(rec)
    again, rec = get_json(path, locale, {**params, 'page': 1, 'page_size': 100}, recoveries); receipts.append(rec)
    clean = (lambda r: projection(r)) if path == '/items' else (lambda r: {k: v for k, v in r.items() if k != 'logo_url'})
    require(again['total'] == total and [clean(r) for r in again['items']] == [clean(r) for r in first['items']], 'Public first page changed during capture')
    require(len(rows) == len({r['id'] for r in rows}) == total, 'Public UUID/page coverage differs')
    return rows, receipts


def new_public_fields(row, f, maker, locale):
    require(row['name'] == f['display_name_' + locale] and row['manufacturer_id'] == f['manufacturer_id'] and row['manufacturer_name'] == maker['display_name_' + locale], 'New localized item/maker name mismatch')
    require((row['brand']['id'] if row['brand'] else None) == f['brand_id'] and row['scale']['id'] == f['scale_id'] and row['series'] is None, 'New brand/scale/series mismatch')
    for k in ('article_number', 'issue_number', 'prototype_model', 'prototype_production_years', 'colour_name', 'release_date'):
        require(row[k] == f[k], 'New public field differs: ' + k)
    require(row['aliases'] == sorted(f['aliases']) and row['merged_into_id'] is None and row['merged_at'] is None, 'New aliases/merge state mismatch')


def verify(x):
    """Called only by explicitly enabled main. Contains no production writes."""
    receipts, recoveries, census = [], [], {}
    items, baseline, media = x['items'], x['baseline'], x['media']
    ledger = x['ledger']; uid_to_cid = x['by_uuid']; expected_total = baseline['total'] + len(items)
    for locale, key in [('ru', 'items_ru'), ('en', 'items')]:
        raw, rs = paged('/items', locale, recoveries); receipts += rs
        rows = sorted(map(projection, raw), key=lambda r: r['id']); current = {r['id']: r for r in rows}; old = {r['id']: r for r in baseline[key]}
        require(len(rows) == expected_total and set(current) == set(old) | set(uid_to_cid), 'Exact old+new UUID union differs')
        require(all(current[uid] == row for uid, row in old.items()), 'An old public field/timestamp/media binding changed')
        require(sum(bool(r['primary_image']) for r in rows) == baseline['primary_media_count'] + len(media), 'Baseline+actual media count differs')
        for uid, cid in uid_to_cid.items():
            f = x['fields'][cid]; new_public_fields(current[uid], f, ledger['manufacturers'][items[cid]['dataset']], locale)
            image = current[uid]['primary_image']
            if cid not in media: require(image is None, 'Unexpected image on an unapproved new card')
            else:
                require(image is not None and image['media_id'] == media[cid]['media_id'] and [image['width'], image['height']] == [960, 640] and image['media_type'] == 'image/webp' and image['content_kind'] == 'prototype_illustration' and image['prototype_granularity'] == 'base_vehicle', 'Actual gallery media binding mismatch')
        census[key] = rows
        print(json.dumps({'phase': 'PUBLIC_CENSUS_LOCALE_VERIFIED', 'locale': locale, 'old_items_exact': len(old), 'current_items': len(rows)}), flush=True)
    refs, maker_checks, logo_checks = {}, [], []
    new_makers = {m['manufacturer_id'] for m in ledger['manufacturers'].values()}
    for locale in ('ru', 'en'):
        for endpoint in ('brands', 'scales', 'series', 'manufacturers'):
            raw, rs = paged('/' + endpoint, locale, recoveries); receipts += rs
            before = baseline['references'][endpoint + '_' + locale]; actual = {r['id']: r for r in raw}; old = {r['id']: r for r in before}
            require(set(actual) == set(old) | (new_makers if endpoint == 'manufacturers' else set()), 'Reference UUID set differs: ' + endpoint)
            require(all({k: actual[uid][k] for k in row} == row for uid, row in old.items()), 'Old reference projection changed: ' + endpoint)
            refs[endpoint + '_' + locale] = [{k: v for k, v in r.items() if k != 'logo_url'} for r in raw]
    print(json.dumps({'phase': 'PUBLIC_REFERENCE_SETS_VERIFIED', 'locale_endpoint_sets': len(refs)}), flush=True)
    def maker_read(pair):
        dataset, locale = pair; m = ledger['manufacturers'][dataset]; doc, rec = get_json('/manufacturers/' + m['manufacturer_id'], locale, None, recoveries); p = doc['manufacturer']; count = sum(v['dataset'] == dataset for v in items.values())
        require(doc['item_count'] == count and p['item_count'] == 0 and p['series_count'] == 0 and doc['series'] == [], 'New maker count/series differs')
        require(p['id'] == m['manufacturer_id'] and p['name'] == p['display_name'] == m['display_name_' + locale] and p['description'] == m['description_' + locale] and p['logo_url'], 'New maker localized fields/logo differ')
        raw, body = fetch(p['logo_url'], 'Own logo ' + dataset, locale, recoveries)
        expected = x['logos'][dataset]
        require(body['content_type'] == 'image/webp' and body['sha256'] == expected['sha256'] and body['bytes'] == expected['bytes'], 'Fresh logo body identity differs')
        with Image.open(BytesIO(raw)) as im:
            im.load(); require(im.format == 'WEBP' and list(im.size) == expected['dimensions'] and not im.getexif() and not im.info.get('exif') and not im.info.get('xmp'), 'Logo decode/dimensions/metadata gate')
            body.update(dimensions=list(im.size), decoded_format='WEBP')
        return {'dataset': dataset, 'locale': locale, 'manufacturer_id': p['id'], 'item_count': count, 'public_projection': {k: v for k, v in p.items() if k != 'logo_url'}}, rec, body
    with ThreadPoolExecutor(max_workers=3) as pool:
        for m, rec, body in pool.map(maker_read, [(d, loc) for d in DATASETS for loc in ('ru', 'en')]): maker_checks.append(m); receipts.append(rec); logo_checks.append(body)
    print(json.dumps({'phase': 'PUBLIC_MAKERS_AND_LOGOS_VERIFIED', 'checks': len(maker_checks)}), flush=True)
    direct_checks = []
    if x['cfg'].get('old_direct_manufacturer_snapshot'):
        snap = ref(x['cfg']['old_direct_manufacturer_snapshot'], x['pins'])
        for old in snap['rows']:
            doc, rec = get_json('/manufacturers/' + old['manufacturer']['id'], old['locale'], None, recoveries); receipts.append(rec)
            require({k: bool(doc['manufacturer']['logo_url']) if k == 'public_logo_present' else doc['manufacturer'][k] for k in old['manufacturer']} == old['manufacturer'] and doc['item_count'] == old['item_count'] and {s['id'] for s in doc['series']} == set(old['series_ids']), 'Old separately pinned direct maker changed')
            direct_checks.append({'id': old['manufacturer']['id'], 'locale': old['locale'], 'exact': True})
    listed = {loc: {r['id']: r for r in census['items_ru' if loc == 'ru' else 'items']} for loc in ('ru', 'en')}
    def card_read(pair):
        uid, locale = pair; cid = uid_to_cid[uid]; row = listed[locale][uid]; doc, rec = get_json('/items/' + uid, locale, None, recoveries); projection_detail = projection(doc); bodies = None; rs = [rec]
        if cid in media:
            require([projection_detail['primary_image']['width'], projection_detail['primary_image']['height']] == [1536, 1024], 'Detail image metadata dimensions')
            projection_detail['primary_image']['width'] = 960; projection_detail['primary_image']['height'] = 640
        require(projection_detail == row, 'New detail/census stable projection mismatch')
        if cid in media:
            # Fresh gallery grant immediately consumed; then re-fetch detail for its fresh grant.
            gallery, gr = get_json('/items', locale, {'manufacturer_id': row['manufacturer_id'], 'q': row['name'], 'page': 1, 'page_size': 100}, recoveries); rs.append(gr)
            exact = [r for r in gallery['items'] if r['id'] == uid]; require(len(exact) == 1 and projection(exact[0]) == row, 'Fresh gallery target mismatch')
            gb = image_body(exact[0]['primary_image']['url'], 'Gallery WebP ' + uid, locale, [960, 640], recoveries)
            fresh, dr = get_json('/items/' + uid, locale, None, recoveries); rs.append(dr); fp = projection(fresh); fp['primary_image']['width'] = 960; fp['primary_image']['height'] = 640; require(fp == row, 'Refreshed detail binding moved')
            db = image_body(fresh['primary_image']['url'], 'Detail WebP ' + uid, locale, [1536, 1024], recoveries); bodies = {'gallery': gb, 'detail': db}
        return {'candidate_id': cid, 'item_id': uid, 'locale': locale, 'public_projection_exact': True, 'image_bodies': bodies}, rs
    details = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for check, rs in pool.map(card_read, [(uid, loc) for uid in sorted(uid_to_cid) for loc in ('ru', 'en')]): details.append(check); receipts += rs
    print(json.dumps({'phase': 'PUBLIC_DETAILS_AND_IMAGE_BODIES_CAPTURED', 'detail_checks': len(details), 'image_targets': len(media)}), flush=True)
    for cid in media:
        pair = [r['image_bodies'] for r in details if r['candidate_id'] == cid]
        require(len(pair) == 2 and all(pair[0][k]['sha256'] == pair[1][k]['sha256'] for k in ('gallery', 'detail')), 'RUEN image body differs')
    for dataset in DATASETS:
        pair = [b for m, b in zip(maker_checks, logo_checks) if m['dataset'] == dataset]
        require(len(pair) == 2 and pair[0]['sha256'] == pair[1]['sha256'], 'RUEN own logo differs')
    for path, digest in x['pins'].items(): require(sha(Path(path).read_bytes()) == digest, 'Bound local input/code changed during public verification')
    return {'status': 'PASS_PUBLIC_SCOPE', 'global_public_census': census, 'public_references': refs, 'maker_checks': maker_checks, 'logo_checks': logo_checks, 'old_direct_manufacturer_checks': direct_checks, 'new_detail_checks': details, 'request_receipts': receipts, 'transport_recoveries': recoveries, 'old_items_exact_RU_EN': True, 'old_primary_bindings_and_timestamps_exact': True, 'new_item_count': len(items), 'new_primary_media_count': len(media), 'unique_reused_native_originals': len({op['original_sha256'] for op in media.values()}), 'local_native_identity_checks': [{'candidate_id': cid, 'source_item_id': op['source_item_id'], 'source_media_id': op['source_media_id'], 'original_sha256': op['original_sha256'], 'actual_owner_original_sha256': op['actual_owner_original_sha256'], 'native_dimensions': x['native_checks'][cid]['dimensions'], 'native_format': x['native_checks'][cid]['format'], 'explicit_original_WEBP_exception': x['native_checks'][cid]['explicit_original_WEBP_exception'], 'root_adoption_ref': x['accepted_media'][cid]['ref']} for cid, op in media.items()], 'new_image_gaps': sorted(set(items) - set(media)), 'total_current_items': expected_total, 'final_primary_media_count': baseline['primary_media_count'] + len(media), 'JSON_GET_count': len(receipts), 'decoded_image_body_GET_count': 10 + 4 * len(media), 'total_successful_GET_count': len(receipts) + 10 + 4 * len(media), 'Owner19_projection_hashes': x['owner_hashes'], 'sarlab_repaired_item_count': 125, 'sarlab_current_repair_adoption': x['sarlab_repair_adoption'], 'sarlab_readonly_legacy_canonical_retained': True, 'prior_expected_only_SarLab_Owner_claims_are_current_proof': False, 'original_SHA_evidence_scope': 'PINNED_ACTUAL_OWNER_UI_AND_LITERAL_HISTORICAL_NATIVE_LINEAGE_NOT_ANONYMOUS_ORIGINAL_DOWNLOAD', 'target_rights_scope': 'Root UI/user reuse authority plus literal historical own-native provenance; no invented fresh rights-checkbox readback field', 'public_field_scope': 'Exact pinned public projections; descriptions/order/editorial/yearssource/canonicalname are Owner19-only, not exposed by anonymous itemDTO', 'separately_pinned_old_direct_manufacturer_projection_preserved': bool(direct_checks), 'atomic_database_snapshot_claim': False, 'new_generation_calls': 0, 'signed_urls_persisted': False, 'authentication_or_cookies_used': False, 'production_mutations': 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binding', type=Path, required=True)
    parser.add_argument('--binding-sha', required=True)
    parser.add_argument('--ledger', type=Path, required=True)
    parser.add_argument('--ledger-sha', required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--local-only', action='store_true')
    args = parser.parse_args()
    require(args.local_only or FINAL_INPUTS_BOUND, 'HTTP gate remains UNBOUND; root review/final binding required')
    x = local_inputs(args.binding, args.binding_sha, args.ledger, args.ledger_sha)
    if args.local_only:
        print(json.dumps({'status': 'PASS_LOCAL_ACTUAL_INPUTS_ONLY', 'HTTP_requests': 0, 'items': len(x['items']), 'media': len(x['media'])})); return
    require(args.output is not None and not args.output.exists(), 'New exclusive actual output path required')
    started = now(); result = verify(x)
    result.update(schema='FIVE_NEW_CATALOGUES_FINAL_ANONYMOUS_VERIFICATION_V3', started_at_utc=started, completed_at_utc=now(), baseline_sha256=BASELINE_SHA, frozen_ledger_sha256=args.ledger_sha, binding_sha256=args.binding_sha, verification_code_sha256=x['pins'][str(Path(__file__).resolve())], input_pins=x['pins'])
    # Repeat immediately before exclusive write; no stale PASS after a local change.
    for path, digest in x['pins'].items(): require(sha(Path(path).read_bytes()) == digest, 'Local input/code changed before PASS write')
    with args.output.open('xb') as f: f.write((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print(json.dumps({k: result[k] for k in ('status', 'new_item_count', 'new_primary_media_count', 'total_current_items', 'final_primary_media_count', 'JSON_GET_count', 'decoded_image_body_GET_count')}))


if __name__ == '__main__':
    try: main()
    except (VerificationFailure, KeyError, ValueError, TypeError) as error:
        raise SystemExit('VERIFICATION_REFUSED: ' + str(error)) from None
