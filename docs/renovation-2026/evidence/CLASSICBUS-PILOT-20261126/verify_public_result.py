#!/usr/bin/env python3
"""Anonymous GET-only Classicbus final verifier. Do not run before root seals all batches.

No cookies, auth, browser/private database, uploads, generation or mutations.
Only a NEW local receipt is written. Signed image grants remain in memory.
Run with the existing backend venv (Pillow), only after reviewing this script.
Public item descriptions/internal canonical names and owner states need separate
actual Owner UI witnesses: the public DTO does not expose those fields.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
import zipfile
from PIL import Image

WORK = Path(__file__).resolve().parent
API = "https://omaverstas.com/api/v1/catalogue"
CLASSICBUS = "d6698452-4ee4-4005-a7e8-30b6a4e5a5b0"
IST = "36be965d-6008-5df4-9d2c-872123272b57"
PAZ = "e4385a97-ef84-4b82-ac7d-fd2bf47dc0f7"
BASELINE_SHA256 = "aaf26d6c03cf227efea1034395d408d94af7cafb5d96570c57d33bb2b7761f90"
ARCHIVE_SHA256 = "556c443e7953e59c6bfac4b67d8f011e5169ba77e9a6c8e9521d660829970569"
LOGO_SHA256 = "63954ba723267e2e58ef82b5b9b476a4a1a35f076229ce32ea727e8144b24e58"
LOGO_ID = "20d571de-40eb-402d-a80d-1560daf7da54"
BATCH04_SHA256 = "d24291828adf9835d8cf9bc72d0125d4bd236a35b9e650c77a43f0a9c8b52df0"
PHYSICAL_VARIANT_CANDIDATE = "CLASSICBUS-PHYSICAL-LIAZ677M-BEIGE-YELLOW-SPARE"
BATCH04_IMAGELESS_CANDIDATES = {"CLASSICBUS-C-40F442823621", PHYSICAL_VARIANT_CANDIDATE}
ROOT_ADOPTION_SHA256 = "0b394f0c9f756fba2212a3a35dd9702ef158639d27cacbe410977a513ade5b22"
LOGO_EXPECTATION_SHA256 = "a0ba8f29d483792f56d1df170760eb924088beb922632a532cf9ad168dd89c49"
LOGO_DERIVATIVE_SHA256 = "c5b585acf630986ac06010772fe0b6ace8ddb22a9b6bb7773243bcf99aedf7a1"
MAX_RESPONSE_BYTES = 20 * 1024**2
LOCALES = ("ru", "en")


class VerificationFailure(RuntimeError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, label):
    if not condition:
        raise VerificationFailure(label)


def field(obj, key, label):
    require(isinstance(obj, dict) and key in obj, label + ": missing actual field " + key)
    return obj[key]


def read_json(name):
    raw = (WORK / name).read_bytes()
    return json.loads(raw), digest(raw)


def fetch_bytes(url, *, label, locale="en"):
    require(urlsplit(url).scheme == "https", label + ": HTTPS required")
    request = Request(url, method="GET", headers={
        "Accept": "application/json,image/webp;q=0.9,*/*;q=0.5",
        "X-OMA-Locale": locale, "Cache-Control": "no-cache",
        "User-Agent": "OMA-Authorized-Anonymous-Classicbus-Final-Readback/1.0",
    })
    try:
        with urlopen(request, timeout=30) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
            status = response.status
            content_type = response.headers.get("Content-Type", "").split(";", 1)[0]
    except HTTPError as error:
        raise VerificationFailure(label + ": HTTP " + str(error.code)) from None
    except (URLError, TimeoutError, OSError):
        raise VerificationFailure(label + ": transport failure (URL omitted)") from None
    require(status == 200, label + ": expected HTTP 200")
    require(len(body) <= MAX_RESPONSE_BYTES, label + ": response exceeds bound")
    return body, {"at_utc": now(), "http_status": status, "bytes": len(body),
                  "content_type": content_type, "sha256": digest(body),
                  "authenticated": False, "signed_url_persisted": False}


def get_json(path, *, locale="en", params=None):
    suffix = path + ("?" + urlencode(params) if params else "")
    raw, receipt = fetch_bytes(API + suffix, label="Catalogue " + path, locale=locale)
    try:
        obj = json.loads(raw)
    except ValueError:
        raise VerificationFailure("Catalogue " + path + ": invalid JSON") from None
    receipt.update(api_path=suffix, locale=locale)
    return obj, receipt


def paged(path, *, locale="en", params=None):
    params = dict(params or {})
    first, rec = get_json(path, locale=locale, params={**params, "page": 1, "page_size": 100})
    total = field(first, "total", path)
    pages = {1: first}
    receipts = [rec]
    with ThreadPoolExecutor(max_workers=4) as pool:
        def read(page):
            return page, get_json(path, locale=locale, params={**params, "page": page, "page_size": 100})
        for page, (obj, receipt) in pool.map(read, range(2, (total + 99) // 100 + 1)):
            require(obj["total"] == total and obj["page"] == page, path + ": pagination changed")
            pages[page] = obj
            receipts.append(receipt)
    rows = [row for page in sorted(pages) for row in pages[page]["items"]]
    require(len(rows) == len({row["id"] for row in rows}) == total,
            path + ": missing or duplicate page UUIDs")
    again, rec = get_json(path, locale=locale, params={**params, "page": 1, "page_size": 100})
    require(again["total"] == total and [x["id"] for x in again["items"]]
            == [x["id"] for x in first["items"]], path + ": changed during paginated census")
    receipts.append(rec)
    return rows, receipts


def item_projection(row):
    """Exact stable projection used by the frozen Classicbus baseline; excludes grants."""
    image = field(row, "primary_image", "item") or {}
    maker = field(row, "manufacturer", "item")
    result = {key: field(row, key, "item") for key in (
        "id", "name", "article_number", "issue_number", "prototype_model",
        "prototype_production_years", "colour_name", "release_date",
        "created_at", "updated_at", "merged_into_id", "merged_at",
    )}
    result.update(
        manufacturer_id=maker["id"], manufacturer_name=maker["name"],
        aliases=sorted(field(row, "aliases", "item")),
        brand={k: row["brand"].get(k) for k in ("id", "name")} if field(row, "brand", "item") else None,
        scale={k: row["scale"].get(k) for k in ("id", "denominator", "display_name")} if field(row, "scale", "item") else None,
        series={k: row["series"].get(k) for k in ("id", "manufacturer_id", "name")} if field(row, "series", "item") else None,
        primary_image={k: image.get(k) for k in (
            "media_id", "media_type", "width", "height", "view_type", "content_kind",
            "prototype_granularity", "alt_text", "attribution_required", "public_attribution",
        )} if image else None,
    )
    return result


def maker_projection(row):
    return {**{key: field(row, key, "manufacturer") for key in (
        "id", "name", "created_at", "updated_at", "description", "display_name",
        "logo_source_url", "logo_attribution", "item_count", "series_count", "is_catalogue_placeholder",
    )}, "public_logo_present": bool(field(row, "logo_url", "manufacturer"))}


def inspect_image(url, *, label, expected_dimensions=None, require_transparency=False):
    raw, receipt = fetch_bytes(url, label=label)
    require(receipt["content_type"] == "image/webp", label + ": HTTP WebP required")
    try:
        with Image.open(BytesIO(raw)) as image:
            image.load()
            dimensions, fmt, mode = list(image.size), image.format, image.mode
            no_exif = not image.getexif() and not image.info.get("exif")
            no_xmp = not image.info.get("xmp") and not image.info.get("XML:com.adobe.xmp")
            alpha = list(image.convert("RGBA").getchannel("A").getextrema())
            metadata_keys = sorted(image.info)
    except (ValueError, OSError):
        raise VerificationFailure(label + ": image decode failed") from None
    require(fmt == "WEBP" and no_exif and no_xmp, label + ": format/metadata check failed")
    if expected_dimensions is not None:
        require(dimensions == list(expected_dimensions), label + ": dimensions mismatch")
    if require_transparency:
        require(mode in ("RGBA", "LA") and alpha[0] < 255 and alpha[1] > 0,
                label + ": visible transparency required")
    else:
        require(alpha == [255, 255], label + ": opaque prototype expected")
    receipt.update(decoded=True, decoded_format=fmt, dimensions=dimensions, mode=mode,
                   alpha_extrema=alpha, no_exif=bool(no_exif), no_xmp=bool(no_xmp), metadata_keys=metadata_keys)
    return receipt


def approved_scope(ledger, documents):
    """Fail closed on unfinished, extra, edited or partially published batches."""
    require(ledger.get("publication_scope_sealed") is True, "Root has not sealed the final publication scope")
    require(ledger.get("state") in ("ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION",
            "COMPLETE_PRODUCTION_PUBLIC_SCOPE_VERIFIED"), "Root publication is not complete")
    require(ledger["baseline_sha256"] == BASELINE_SHA256, "Ledger baseline differs")
    require(ledger["manufacturer"]["id"] == CLASSICBUS
            and ledger["manufacturer"]["status"] == "published", "Expected actual published Classicbus maker")
    require(ledger["generation_calls"] == 0 and ledger["published_media"] == []
            and ledger["code_deployment"] is False and ledger["direct_database_mutation"] is False,
            "Unexpected generation/media/deployment/database mutation scope")
    declared = ledger.get("publication_batches")
    require(isinstance(declared, list) and declared, "Final exact batch inventory required")
    names = [row["filename"] for row in declared]
    require(len(names) == len(set(names)) and set(names) == set(documents),
            "Final batch inventory does not exactly match immutable batch files")
    expected, batch_by_candidate = {}, {}
    for ref in declared:
        name = ref["filename"]
        require(re.fullmatch(r"publication-plan-batch-[0-9]{2}\.json", name) is not None,
                "Unexpected publication batch filename")
        doc, sha = documents[name]
        exact_batch04 = name == "publication-plan-batch-04.json" and sha == BATCH04_SHA256
        require(sha == ref["sha256"] and doc["status"].startswith("SEALED_")
                and bool(doc.get("sealed_at_utc")), "Publication batch not sealed or hash differs")
        require(doc["manufacturer_id"] == CLASSICBUS
                and doc["frozen_public_baseline_sha256"] == BASELINE_SHA256
                and (doc.get("source_archive_sha256") == ARCHIVE_SHA256
                     or (exact_batch04 and "source_archive_sha256" not in doc)),
                "Batch source identity differs")
        require(doc["count"] == ref["count"] == len(doc["rows"]), "Batch count differs")
        batch_number = int(name[-7:-5])
        for row in doc["rows"]:
            candidate = row["candidate_id"]
            exact_batch04 = name == "publication-plan-batch-04.json" and sha == BATCH04_SHA256
            physical_action = (exact_batch04 and candidate == PHYSICAL_VARIANT_CANDIDATE
                and row["proposed_action"] == "CREATE_ONE_PHYSICAL_RELEASE_WITH_UNASSIGNED_RETAIL_CODES"
                and row["release_identity"].get("physical_variant_uniquely_resolved_independently_of_code") is True
                and row["release_identity"].get("raw_factory_code_assignment_status") == "UNRESOLVED_DO_NOT_ASSIGN_A_OR_C_OR_A78")
            require(candidate not in expected and (row["proposed_action"] == "CREATE" or physical_action)
                    and row["existing_uuid"] is None, "Duplicate candidate or non-create plan row")
            fields = row["catalogue_fields"]
            require(fields["manufacturer_id"] == CLASSICBUS and fields["article_number"] is None,
                    "Wrong maker or unverified factory article asserted")
            media = row.get("media")
            ordinary_imageless = isinstance(media, dict) and media.get("donor_media_id") is None
            adopted_batch04_imageless = (exact_batch04 and candidate in BATCH04_IMAGELESS_CANDIDATES
                                        and "media" not in row)
            require((ordinary_imageless or adopted_batch04_imageless) and row["new_generation_allowed"] is False,
                    "Plan image scope differs from confirmed imageless cards")
            expected[candidate] = row
            batch_by_candidate[candidate] = batch_number
    require(ledger.get("approved_item_count") == len(expected), "Final ledger count differs from sealed batches")
    items = ledger["new_items"]
    require(len(items) == len(expected), "Incomplete or extra actual publication ledger")
    mapping = {}
    for row in items:
        candidate = row["candidate_id"]
        require(candidate in expected and candidate not in mapping and row["state"] == "published",
                "Unexpected/duplicate/unpublished actual candidate")
        require(row["batch"] == batch_by_candidate[candidate]
                and row["comparison_code_key"] == expected[candidate]["comparison_code_key_not_factory_article"],
                "Actual ledger candidate/batch/comparison code differs")
        require(isinstance(row["id"], str) and re.fullmatch(r"[0-9a-f-]{36}", row["id"]) is not None,
                "Actual published UUID required")
        mapping[candidate] = row["id"]
    require(len(set(mapping.values())) == len(mapping), "Duplicate actual target UUID")
    return expected, mapping


def check_item(row, expected_row, candidate, item_id, locale, brands):
    e = expected_row["catalogue_fields"]
    require(row["id"] == item_id and row["manufacturer"]["id"] == CLASSICBUS,
            candidate + ": wrong actual item/maker UUID")
    require(row["name"] == e["display_name_" + locale], candidate + ": localized public title differs")
    for key in ("article_number", "issue_number", "prototype_model", "prototype_production_years",
                "colour_name", "release_date"):
        require(field(row, key, candidate) == e[key], candidate + ": public field differs: " + key)
    require(row["series"] is None and e["series_id"] is None
            and row["merged_into_id"] is None and row["merged_at"] is None,
            candidate + ": unexpected series/merge")
    require(sorted(row["aliases"]) == sorted(e["aliases"]), candidate + ": aliases differ")
    brand = row["brand"]
    require((brand["id"] if brand else None) == e["brand_id"], candidate + ": brand UUID differs")
    if brand:
        require(brand == brands[brand["id"]], candidate + ": canonical brand DTO differs")
    require(row["scale"]["id"] == e["scale_id"] and row["scale"]["denominator"] == 43
            and row["scale"]["display_name"] == "1:43", candidate + ": scale differs")
    require(field(row, "primary_image", candidate) is None, candidate + ": unexpected image binding")
    require(bool(row["created_at"]) and bool(row["updated_at"]), candidate + ": actual timestamps missing")
    return {"name": row["name"], "brand_id": e["brand_id"], "scale_id": e["scale_id"],
            "article_number": row["article_number"], "prototype_model": row["prototype_model"],
            "colour_name": row["colour_name"], "primary_image": None, "status": "PASS"}


def check_maker_count(detail, expected_count):
    # Nested manufacturer counts are DTO defaults; only top-level count is authoritative.
    require(field(detail, "item_count", "Classicbus maker detail") == expected_count,
            "Classicbus authoritative top-level count differs")
    require(field(detail, "series", "Classicbus maker detail") == [], "Unexpected Classicbus published series")


def old_preservation(baseline, projections, ids, locale):
    old = {row["id"]: row for row in baseline["items_ru" if locale == "ru" else "items"]}
    require(set(projections) - set(old) == ids and not set(old) - set(projections),
            "Unexpected added or removed public UUIDs in " + locale)
    require(all(projections[item_id] == row for item_id, row in old.items()),
            "Old public fields/timestamps/media bindings changed in " + locale)
    return old


def local_source_checks(ledger):
    audit, audit_sha = read_json("research-intake-audit.json")
    archive_raw = Path(audit["source_archive_path"]).read_bytes()
    require(audit["source_archive_sha256"] == ARCHIVE_SHA256
            and digest(archive_raw) == ARCHIVE_SHA256,
            "Original research archive changed")
    with zipfile.ZipFile(BytesIO(archive_raw)) as package:
        names = package.namelist()
        checksum_names = [name for name in names if name.endswith("/SHA256SUMS.txt")]
        require(len(checksum_names) == 1, "Expected one original archive checksum inventory")
        prefix = checksum_names[0].rsplit("/", 1)[0] + "/"
        checksum_count = 0
        for line in package.read(checksum_names[0]).decode("utf-8-sig").splitlines():
            if not line.strip():
                continue
            sha, name = line.split(maxsplit=1)
            member = prefix + name.lstrip("*").strip()
            require(member in names and digest(package.read(member)) == sha,
                    "Original declared archive member checksum differs")
            checksum_count += 1
        require(checksum_count == audit["declared_checksum_count"] == 25,
                "Expected all 25 original declared archive checksums")
    logo_audit, logo_audit_sha = read_json("provided-logo-audit.json")
    validator_receipt, validator_receipt_sha = read_json("source-relations-xlsx-audit.json")
    require(validator_receipt["archive_validator_executed"] is True
            and validator_receipt["archive_validator_result"] == "PASS",
            "Actual reviewed read-only validator receipt incomplete")
    logo = ledger["logo"]
    require(logo["input_sha256"] == LOGO_SHA256 and logo["logo_id"] == LOGO_ID
            and logo["status"] == "succeeded" and logo["result_code"] == "CATALOGUE_LOGO_ACTIVATED"
            and logo["owner_confirmed_generated_for_oma"] is True and logo["submissions"] == 1,
            "Actual successful own-logo operation differs")
    for entry in logo_audit["logos"]:
        raw = Path(entry["path"]).read_bytes()
        require(digest(raw) == entry["sha256"] == LOGO_SHA256, "Supplied original logo changed")
        with Image.open(BytesIO(raw)) as image:
            image.load()
            require(image.format == "PNG" and image.size == (1536, 1024) and image.mode == "RGBA"
                    and image.getchannel("A").getextrema()[0] == 0, "Supplied original logo format differs")
    return {"source_archive_sha256": ARCHIVE_SHA256, "source_archive_unchanged": True,
            "declared_archive_checksums_recomputed": checksum_count,
            "all_25_declared_archive_checksums": "PASS",
            "archive_builder_code_executed": False, "archive_read_only_validator_executed": True,
            "archive_read_only_validator_member": audit["validator_static_review"]["member"],
            "prior_read_only_validator_receipt_sha256": validator_receipt_sha,
            "read_only_validator_rerun_by_this_verifier": False, "intake_audit_sha256": audit_sha,
            "logo_input_sha256": LOGO_SHA256, "logo_original_format": "PNG", "logo_original_mode": "RGBA",
            "logo_original_dimensions": [1536, 1024], "logo_audit_sha256": logo_audit_sha}


def check_root_adoption(adoption, documents):
    row = adoption["physical_article_null_row"]
    require(adoption["actual_published_cards"] == 67
            and adoption["approved_sealed_batches"] == [1, 2, 3, 4]
            and adoption["no_generation"] is True
            and set(documents) == {"publication-plan-batch-%02d.json" % i for i in (1, 2, 3, 4)},
            "Actual final four-batch/67-card scope differs from root adoption")
    require(row["candidate_id"] == PHYSICAL_VARIANT_CANDIDATE
            and row["batch_04_sha256"] == documents["publication-plan-batch-04.json"][1] == BATCH04_SHA256
            and row["root_actual_3_photos_viewed"] is True
            and row["actual_classicbus_box_scale_1_43_and_677M_1978_base_visible"] is True
            and row["rear_spare_wheel_visible"] is True
            and row["approved_action"] == "CREATE_ONE_PHYSICAL_RELEASE_WITH_UNASSIGNED_RETAIL_CODES"
            and row["article_number"] is None
            and row["A_C_A78_factory_mapping"] == "UNRESOLVED_NO_AUTOMERGE_OR_THREE_DUPLICATES"
            and row["1978_not_release_date"] is True, "Exact physical-variant root adoption differs")


def check_logo_expectation(proof):
    require(proof["source_sha256"] == LOGO_SHA256
            and proof["code_matches_deployed_application_SHA"] == "2d7afe9a438d82ca4dfa04a5f419412d177c2cb1"
            and proof["processor_file"] == "backend/src/scale_model_collection/media_processing.py"
            and proof["processor_sha256"] == "ad8d0151505cec8e5023dcee28c3ec1c77e544ea958d0413e998ffc86772cb44"
            and proof["source_dimensions"] == [1536, 1024]
            and proof["gallery_dimensions"] == [960, 640]
            and proof["independently_reproduced_logo_dimensions"] == [960, 540]
            and proof["local_reproduction_sha256"] == LOGO_DERIVATIVE_SHA256
            and proof["in_memory_reproduction_only"] is True
            and proof["output_image_files_written"] == 0 and proof["production_mutations"] is False,
            "Independent original/code-derived logo expectation differs")
    return (960, 540), LOGO_DERIVATIVE_SHA256


def verify():
    ledger, ledger_sha = read_json("production-mutation-ledger.json")
    baseline, baseline_sha = read_json("preflight-public-catalogue.json")
    require(baseline_sha == BASELINE_SHA256 and baseline["total"] == 1397
            and baseline["primary_media_reference_count"] == 1307 and len(baseline["manufacturers"]) == 13,
            "Expected exact frozen 1397/1307/13-maker baseline")
    documents = {p.name: read_json(p.name) for p in sorted(WORK.glob("publication-plan-batch-*.json"))}
    adoption, adoption_sha = read_json("root-final-scope-adoption.json")
    require(adoption_sha == ROOT_ADOPTION_SHA256, "Immutable final root scope adoption changed")
    check_root_adoption(adoption, documents)
    expected, mapping = approved_scope(ledger, documents)
    count, ids = len(expected), set(mapping.values())
    require(count == 67, "Expected final adopted 67 actual published cards")
    logo_proof, logo_proof_sha = read_json("logo-dimensions-independent-reproduction.json")
    require(logo_proof_sha == LOGO_EXPECTATION_SHA256, "Independent logo reproduction proof changed")
    expected_logo_dimensions, expected_logo_sha = check_logo_expectation(logo_proof)
    require(digest((WORK.parent.parent / logo_proof["processor_file"]).read_bytes())
            == logo_proof["processor_sha256"], "Locally reviewed production logo processor bytes changed")
    require(not ids.intersection(row["id"] for row in baseline["items"]), "New target UUID overlaps old item")
    result = {"schema": "CLASSICBUS_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1", "started_at_utc": now(),
        "production_mutations": False, "cookies_or_authorization_used": False, "private_database_access": False,
        "signed_urls_persisted": False, "public_image_downloads_saved_to_disk": False,
        "input_sha256": {"ledger": ledger_sha, "baseline": baseline_sha,
                         "root_final_scope_adoption": adoption_sha,
                         "independent_logo_reproduction": logo_proof_sha,
                         "batches": {name: sha for name, (_, sha) in documents.items()}},
        "source_preservation": local_source_checks(ledger), "request_receipts": [], "items": [],
        "coverage_limits": [
            "Paginated HTTPS capture is not an atomic database snapshot; first pages are checked again.",
            "Public item descriptions, internal canonical names, original logo SHA and owner states need separate actual Owner UI evidence.",
            "Old item preservation covers the exact frozen RU/EN public fields including timestamps and primary media bindings, not private database contents.",
            "Known public maker set includes frozen known IDs, final generic listing and all published item maker IDs. Empty grouped/private makers are not independently enumerable anonymously.",
            "Only presence and public metadata of old logos are compared; original old logo byte equality is not asserted.",
        ]}
    brands = {row["id"]: row for row in baseline["brands"]}
    projections, live = {}, {}
    for locale in LOCALES:
        rows, receipts = paged("/items", locale=locale)
        result["request_receipts"].extend(receipts)
        live[locale] = {row["id"]: row for row in rows}
        projections[locale] = {row["id"]: item_projection(row) for row in rows}
        require(len(rows) == 1397 + count, "Final global public count differs in " + locale)
        old_preservation(baseline, projections[locale], ids, locale)
        require({r["id"] for r in rows if r["manufacturer"]["id"] == CLASSICBUS} == ids,
                "Classicbus published UUID set differs in " + locale)
        require(sum(r["primary_image"] is not None for r in rows) == 1307,
                "Global primary image reference count changed")
        require({r["id"] for r in rows if r["primary_image"] is None}
                == set(baseline["missing_primary_item_ids"]) | ids, "Missing image UUID set differs")
        ist = [r for r in rows if r["manufacturer"]["id"] == IST]
        require(len(ist) == 150 and sum(r["primary_image"] is not None for r in ist) == 63,
                "Existing IST150/63 scope changed")
    for candidate, e in expected.items():
        item_id = mapping[candidate]
        result["items"].append({"candidate_id": candidate, "comparison_code_key": e["comparison_code_key_not_factory_article"],
            "item_id": item_id, "locales": {loc: check_item(live[loc][item_id], e, candidate, item_id, loc, brands)
                                           for loc in LOCALES}})
    with ThreadPoolExecutor(max_workers=4) as pool:
        def read_detail(pair):
            candidate, locale = pair
            detail, rec = get_json("/items/" + mapping[candidate], locale=locale)
            check_item(detail, expected[candidate], candidate, mapping[candidate], locale, brands)
            require(item_projection(detail) == projections[locale][mapping[candidate]],
                    "New item detail/list public projection differs")
            return rec
        for rec in pool.map(read_detail, [(c, loc) for c in expected for loc in LOCALES]):
            result["request_receipts"].append(rec)
    old_makers = {(d["locale"], d["manufacturer"]["id"]): d for d in baseline["manufacturer_details_ru_en"]}
    maker_receipts = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        def read_old_maker(pair):
            locale, mid = pair
            detail, rec = get_json("/manufacturers/" + mid, locale=locale)
            old = old_makers[pair]
            require(maker_projection(detail["manufacturer"]) == old["manufacturer"]
                    and detail["item_count"] == old["item_count"]
                    and detail.get("series_count") == old["series_count"], "Old manufacturer public fields changed")
            return {"locale": locale, "manufacturer_id": mid, "status": "PASS"}, rec
        for row, rec in pool.map(read_old_maker, old_makers):
            maker_receipts.append(row)
            result["request_receipts"].append(rec)
    logo_bodies, new_makers = {}, []
    for locale in LOCALES:
        # Fresh grant consumed immediately, before the other locale or remaining lookups.
        detail, rec = get_json("/manufacturers/" + CLASSICBUS, locale=locale)
        result["request_receipts"].append(rec)
        check_maker_count(detail, count)
        maker = detail["manufacturer"]
        require(maker["id"] == CLASSICBUS and maker["name"] == ledger["manufacturer"]["display_name_" + locale]
                and maker["display_name"] == ledger["manufacturer"]["display_name_" + locale]
                and maker["description"] == ledger["manufacturer"]["description_" + locale]
                and maker["is_catalogue_placeholder"] is False and maker["logo_source_url"] is None
                and maker["logo_attribution"] is None, "New Classicbus localized maker fields differ")
        require(bool(maker["logo_url"]), "New Classicbus public logo missing")
        logo_bodies[locale] = inspect_image(maker["logo_url"], label="Classicbus logo " + locale,
                                          expected_dimensions=expected_logo_dimensions, require_transparency=True)
        require(logo_bodies[locale]["sha256"] == expected_logo_sha,
                "Public logo bytes differ from independently reproduced native-source/production-code derivative")
        new_makers.append({"locale": locale, "manufacturer": maker_projection(maker), "item_count": detail["item_count"]})
    require(logo_bodies["ru"]["sha256"] == logo_bodies["en"]["sha256"], "RU/EN shared public logo bytes differ")
    generic, recs = paged("/manufacturers")
    result["request_receipts"].extend(recs)
    old_generic_ids = {r["id"] for r in baseline["generic_manufacturer_listing"]}
    require({r["id"] for r in generic} == old_generic_ids | {CLASSICBUS}, "Generic maker UUID set differs")
    old_known = {r["id"] for r in baseline["manufacturers"]}
    known_now = old_known | {r["id"] for r in generic} | {r["manufacturer"]["id"] for r in live["en"].values()}
    require(known_now == old_known | {CLASSICBUS} and len(known_now) == 14, "Known public maker set differs")
    for path, key in (("/brands", "brands"), ("/scales", "scales")):
        rows, recs = paged(path)
        result["request_receipts"].extend(recs)
        require(sorted(rows, key=lambda r: r["id"]) == sorted(baseline[key], key=lambda r: r["id"]),
                "Canonical " + key + " lookup changed")
    require(digest((WORK / "production-mutation-ledger.json").read_bytes()) == ledger_sha,
            "Root ledger changed during final verification")
    require(digest((WORK / "preflight-public-catalogue.json").read_bytes()) == baseline_sha,
            "Frozen baseline changed during final verification")
    require(digest((WORK / "root-final-scope-adoption.json").read_bytes()) == adoption_sha,
            "Root final scope adoption changed during verification")
    require(digest((WORK / "logo-dimensions-independent-reproduction.json").read_bytes()) == logo_proof_sha,
            "Independent logo reproduction proof changed during verification")
    require({p.name for p in WORK.glob("publication-plan-batch-*.json")} == set(documents),
            "Publication batch file set changed during verification")
    for name, (_, sha) in documents.items():
        require(digest((WORK / name).read_bytes()) == sha, "Immutable publication batch changed during verification")
    paz_ids = [r["id"] for r in baseline["items"] if r["brand"] and r["brand"]["id"] == PAZ]
    result.update(status="PASS_PUBLIC_SCOPE", completed_at_utc=now(), verified_published_items=count,
        new_illustrated_items=0, new_unillustrated_items=count, generation_calls=0,
        global_public_census={"status": "PASS", "total": 1397 + count, "old_ids_preserved": 1397,
            "old_item_projection_changed_fields": [], "both_locales_compared": list(LOCALES),
            "primary_media_reference_count": 1307, "new_ids": sorted(ids),
            "old_missing_primary_ids_preserved": baseline["missing_primary_item_ids"],
            "compared_old_fields": list(baseline["items"][0]),
            "items": sorted(projections["en"].values(), key=lambda r: r["id"]),
            "items_ru": sorted(projections["ru"].values(), key=lambda r: r["id"])},
        old_IST_scope={"items": 150, "primary_media_references": 63, "all_public_projection_fields_unchanged": True},
        old_PAZ_scope={"canonical_brand_id": PAZ, "old_item_ids": paz_ids, "all_public_projection_fields_unchanged": True},
        known_public_manufacturers={"before": 13, "after": 14, "sole_added_id": CLASSICBUS,
            "private_all_state_enumerated": False, "old_manufacturer_checks": maker_receipts,
            "new_manufacturer_checks": new_makers},
        new_shared_public_logo={"status": "PASS", "logo_id_from_actual_owner_operation": LOGO_ID,
            "logo_id_independently_exposed_publicly": False, "original_sha_from_owner_operation": LOGO_SHA256,
            "PNG_to_WebP_hash_equality_tested": False, "fresh_grants_consumed_immediately": True,
            "expected_dimensions_from_native_source_and_production_code": list(expected_logo_dimensions),
            "public_derivative_bytes_match_independent_local_reproduction": True,
            "original_logo_is_not_forced_to_3_to_2_after_alpha_trim": True,
            "same_RU_EN_body_hash": True, "locales": logo_bodies},
        brand_and_scale_lookups_unchanged=True,
        item_descriptions={"status": "NOT_EXPOSED_PUBLIC_API", "requires_actual_owner_ui_witness": True})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="NEW receipt path inside this work directory")
    args = parser.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = (args.output or WORK / ("final-public-verification-" + stamp + ".json")).resolve()
    if not output.is_relative_to(WORK) or output.exists():
        parser.error("Output must be a NEW path inside the Classicbus work directory")
    try:
        result = verify()
    except VerificationFailure as error:
        result = {"schema": "CLASSICBUS_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1", "status": "FAILED",
                  "at_utc": now(), "error": str(error), "production_mutations": False, "signed_urls_persisted": False}
    except Exception as error:
        result = {"schema": "CLASSICBUS_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1", "status": "FAILED",
                  "at_utc": now(), "error_type": type(error).__name__, "error": "Unexpected error; URL and response omitted",
                  "production_mutations": False, "signed_urls_persisted": False}
    with output.open("x") as stream:
        stream.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "receipt": str(output), "receipt_sha256": digest(output.read_bytes()),
                      "verified_published_items": result.get("verified_published_items"), "error": result.get("error")}, ensure_ascii=False))
    return 1 if result["status"] == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
