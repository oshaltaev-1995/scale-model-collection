#!/usr/bin/env python3
"""Anonymous, read-only final verification of the reviewed IST Models import.

Review before running. Run only after root finishes Owner UI publication and
freezes its ledger. Only HTTPS GET is used; no cookies, auth, database, browser,
upload, generation, source execution, or production mutation. Media read grants
stay in memory. A NEW JSON receipt inside this work folder is the only write.

The frozen plan has all 150 eligible releases; it is never rewritten here.
Descriptions/canonical internal names/original-media hashes are not exposed by
the anonymous item API and need separate actual Owner UI evidence.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
import zipfile

from PIL import Image

WORK = Path(__file__).resolve().parent
API = "https://omaverstas.com/api/v1/catalogue"
IST = "36be965d-6008-5df4-9d2c-872123272b57"
TECHNOPARK = "c3cac1d9-86c5-4620-a5a0-d87fc82f6661"
PLAN_SHA256 = "851510927c7e5ef42b3732cff9c6fcf7d47358bb6ad3a544a65b8f7e4464c1e8"
V1_PLAN_SHA256 = "81edd7aa10a1954d67d3ffb3896a194b8d5f9c6e70900f307811704a510663a5"
MEDIA_PLAN_SHA256 = "ed9c800c79b4dfeb24d6fa3e19c05e7a30e44e1c3b895f2c9d9f5340f5a93fbc"
V2_MEDIA_PLAN_SHA256 = "f7a8f7f4c6f2ad7f7536ed7ec710f7dd91ef28ab081804302e8dcbc9ff5bc6fb"
V1_MEDIA_PLAN_SHA256 = "88890435a68a1c1573eca7dcaa95d0dba6573cb6c2bf220458e516ef549d6386"
BASELINE_SHA256 = "aeed56c97b7395503fe3f5460826d314d2b05e5a829c44de1644ae60258e02e5"
ARCHIVE_SHA256 = "a32b06d62da9920287d1960499bcab2f29677b498b15c6bcbd3e96b92845f0ee"
MAX_RESPONSE_BYTES = 20 * 1024**2
LOCALES = ("ru", "en")
NULL_FIELDS = ("series", "issue_number", "prototype_production_years", "release_date", "merged_into_id", "merged_at")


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
        "User-Agent": "OMA-Authorized-Anonymous-IST-Final-Readback/1.0",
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
    """Exact stable projection used by the frozen IST baseline; excludes grants."""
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


def check_ist_maker_counts(detail, expected_item_count):
    # ManufacturerDetail intentionally leaves the nested manufacturer's count
    # fields at DTO defaults. The top-level count and actual series array are
    # the authoritative detail response values.
    require(field(detail, "item_count", "IST manufacturer detail") == expected_item_count,
            "IST authoritative top-level item count differs")
    series = field(detail, "series", "IST manufacturer detail")
    require(isinstance(series, list) and not series,
            "IST unexpectedly has published series")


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


def source_preservation(audit):
    archive = Path(audit["source_archive_path"])
    raw = archive.read_bytes()
    require(digest(raw) == ARCHIVE_SHA256 == audit["source_archive_sha256"], "Original research archive changed")
    count = 0
    with zipfile.ZipFile(BytesIO(raw)) as package:
        names = package.namelist()
        checksums = [name for name in names if name.endswith("SHA256SUMS.txt")]
        require(len(checksums) == 1, "One original source checksum file required")
        for line in package.read(checksums[0]).decode("utf-8-sig").splitlines():
            if not line.strip():
                continue
            sha, name = line.split(maxsplit=1)
            name = name.lstrip("*").strip()
            require(name in names and digest(package.read(name)) == sha,
                    "Original archive checksum mismatch")
            count += 1
    require(count == 15, "Original archive checksum inventory changed")
    return {"source_archive_sha256": ARCHIVE_SHA256, "all_15_declared_checksums": "PASS",
            "source_archive_unchanged": True, "archive_code_executed": False}


def check_media_chronology(v1_media_plan, v2_media_plan, current_media_plan):
    """Permit only the two reviewed additions to the sealed original scope."""
    versions = []
    for document in (v1_media_plan, v2_media_plan, current_media_plan):
        entries = document["rows"]
        by_article = {row["article"]: row for row in entries}
        require(len(by_article) == len(entries) == document["target_count"],
                "Media-plan chronology contains duplicate targets or a wrong count")
        versions.append(by_article)
    for earlier, later, added in ((versions[0], versions[1], "IST016"),
                                  (versions[1], versions[2], "IST040")):
        require(set(later) - set(earlier) == {added}
                and not set(earlier) - set(later)
                and all(later[a] == earlier[a] for a in earlier),
                "Media-plan chronology exceeds the sole approved addition " + added)
    for entries, added, donor in ((versions[1], "IST016", "IST007"),
                                  (versions[2], "IST040", "IST017")):
        require(all(entries[added][key] == entries[donor][key] for key in (
            "source_item_id", "source_media_id", "source_original_sha256", "upload_path", "byte_size",
        )), added + ": approved addition must reuse the exact traced " + donor + " original")


def ledger_targets(ledger, plan, media_plan):
    expected = {row["candidate_id"]: row for row in plan["rows"]}
    require(len(expected) == 150, "Final plan requires 150 unique articles")
    rows = field(ledger, "new_items", "ledger")
    require(set(rows) == set(expected), "Final ledger must contain exactly the 150 eligible article keys")
    require(all(row.get("state") == "published" for row in rows.values()), "All 150 ledger items must be published")
    mapping = {article: row["item_id"] for article, row in rows.items()}
    require(len(set(mapping.values())) == 150, "Ledger repeats an item UUID")
    media = field(ledger, "media", "ledger")
    approved_rows = field(media_plan, "rows", "media plan")
    approved = {row["article"]: row for row in approved_rows}
    require(len(approved) == len(approved_rows) == media_plan["target_count"] > 0,
            "Approved media plan has duplicate targets or an invalid count")
    require(set(approved).issubset(expected), "Approved media plan has an unexpected target article")
    require(len({row["source_original_sha256"] for row in approved_rows})
            == media_plan["unique_original_sha_count"], "Approved original SHA count differs")
    require(len({row["source_item_id"] for row in approved_rows})
            == media_plan["unique_source_item_count"], "Approved source item count differs")
    require(media_plan.get("generation_calls") == 0
            and media_plan.get("source_transformations") == [],
            "Approved media plan must not generate or transform images")
    require(set(media) == set(approved),
            "Ledger media must contain exactly every approved media-plan target")
    require(len({row.get("media_id") for row in media.values()}) == len(media),
            "Each target must have its own unique registered media UUID")
    for article, row in media.items():
        authorized = approved[article]
        require(row.get("state") == "published", article + ": media is not finally published")
        require(row.get("item_id") == authorized["item_id"] == mapping[article],
                article + ": approved-plan/ledger media target mismatch")
        require(bool(row.get("media_id")), article + ": media UUID required")
        for key in ("source_item_id", "source_media_id", "source_original_sha256"):
            require(row.get(key) == authorized[key], article + ": media lineage differs " + key)
        require(row.get("sha256") == authorized["source_original_sha256"],
                article + ": Owner-recorded original SHA differs from authorized donor")
        require(row.get("content_kind") == authorized["content_kind"] == "prototype_illustration"
                and row.get("prototype_granularity") == authorized["prototype_granularity"] == "base_vehicle"
                and row.get("rights_basis") == authorized["rights_basis"] == "generated",
                article + ": expected honest base_vehicle prototype scope")
        require(row.get("transforms") == authorized["transforms"] == []
                and row.get("new_generation") is False,
                article + ": unexpected transform or new generation")
        require(row.get("owner_server_original_sha_verified") is True,
                article + ": actual Owner original-SHA witness missing")
    require(ledger.get("generation_calls") == 0, "This task forbids new generation")
    return expected, mapping, media


def check_item(row, expected, article, item_id, media, locale):
    wanted = expected["catalogue_fields"]
    require(row["id"] == item_id and row["manufacturer"]["id"] == IST, article + ": identity mismatch")
    require(row["name"] == wanted["display_name_" + locale], article + ": localized title mismatch " + locale)
    for key in ("article_number", "prototype_model", "colour_name"):
        require(field(row, key, article) == wanted[key], article + ": exact plan field differs " + key)
    require(sorted(row["aliases"]) == sorted(wanted["aliases"]), article + ": aliases differ")
    for key in NULL_FIELDS:
        require(field(row, key, article) is None, article + ": expected unasserted/null " + key)
    brand = field(row, "brand", article)
    require((brand["id"] if brand else None) == wanted["brand_id"], article + ": canonical brand/null mismatch")
    scale = field(row, "scale", article)
    require(scale and scale["id"] == wanted["scale_id"] and scale["denominator"] == 43,
            article + ": 1:43 scale UUID/denominator mismatch")
    image = field(row, "primary_image", article)
    if article not in media:
        require(image is None, article + ": unexpected image not recorded by published media ledger")
    else:
        require(image and image["media_id"] == media[article]["media_id"], article + ": media binding mismatch")
        require(image["content_kind"] == "prototype_illustration"
                and image["prototype_granularity"] == "base_vehicle", article + ": image scope mismatch")
        require(image["media_type"] == "image/webp", article + ": expected public WebP")
    return {"name": row["name"], "article_number": row["article_number"],
            "prototype_model": row["prototype_model"], "colour_name": row["colour_name"],
            "brand": brand, "scale": {key: scale[key] for key in ("id", "denominator", "display_name")},
            "null_fields_checked": list(NULL_FIELDS), "primary_media_id": image["media_id"] if image else None,
            "description_keys_actually_exposed": [key for key in row if key.startswith("description")]}


def fresh_target_media_bodies(article, expected, item_id, media):
    """Consume each real grant immediately; retained census grants may expire."""
    receipts = []
    page, receipt = get_json("/items", locale="en", params={
        "manufacturer_id": IST, "q": article, "page": 1, "page_size": 100,
    })
    receipts.append(receipt)
    matches = [row for row in field(page, "items", article + " fresh gallery query")
               if row["id"] == item_id]
    require(len(matches) == 1, article + ": fresh scoped query must return exactly the target UUID")
    gallery_row = matches[0]
    check_item(gallery_row, expected, article, item_id, media, "en")
    gallery = field(gallery_row, "primary_image", article)
    require((gallery["width"], gallery["height"]) == (960, 640),
            article + ": required fresh gallery metadata dimensions mismatch")
    gallery_body = inspect_image(gallery["url"], label=article + " fresh gallery",
                                 expected_dimensions=(960, 640))
    # Fetch this grant after consuming the gallery, then decode it immediately.
    detail, receipt = get_json("/items/" + item_id, locale="en")
    receipts.append(receipt)
    check_item(detail, expected, article, item_id, media, "en")
    image = field(detail, "primary_image", article)
    require((image["width"], image["height"]) == (1536, 1024),
            article + ": required fresh detail metadata dimensions mismatch")
    detail_body = inspect_image(image["url"], label=article + " fresh detail",
                                expected_dimensions=(1536, 1024))
    return article, {"gallery": gallery_body, "detail": detail_body}, receipts


def verify():
    ledger, ledger_sha = read_json("production-mutation-ledger.json")
    plan, plan_sha = read_json("publication-plan.json")
    v1_plan, v1_plan_sha = read_json("publication-plan-v1-sealed.json")
    media_plan, media_plan_sha = read_json("media-upload-plan.json")
    v2_media_plan, v2_media_plan_sha = read_json("media-upload-plan-v2-sealed.json")
    v1_media_plan, v1_media_plan_sha = read_json("media-upload-plan-v1-sealed.json")
    require(media_plan_sha == MEDIA_PLAN_SHA256 == ledger["approved_media_plan"]["sha256"],
            "Frozen approved media plan changed")
    require(v1_media_plan_sha == V1_MEDIA_PLAN_SHA256 == media_plan["previous_plan_sha256"]
            == v2_media_plan["previous_plan_sha256"],
            "Sealed original media plan changed")
    require(v2_media_plan_sha == V2_MEDIA_PLAN_SHA256 == media_plan["previous_plan_v2_sha256"],
            "Sealed second media plan changed")
    check_media_chronology(v1_media_plan, v2_media_plan, media_plan)
    require(ledger["approved_media_plan"]["target_count"] == media_plan["target_count"]
            and ledger["approved_media_plan"]["unique_original_sha_count"] == media_plan["unique_original_sha_count"],
            "Ledger approved media-plan counts differ")
    require(v1_plan_sha == V1_PLAN_SHA256, "Sealed original v1 plan changed")
    before = {r["candidate_id"]: r["catalogue_fields"] for r in v1_plan["rows"]}
    after = {r["candidate_id"]: r["catalogue_fields"] for r in plan["rows"]}
    require(set(before) == set(after), "Amendment changed candidate membership")
    changed = [(a, k, before[a][k], after[a][k]) for a in before for k in before[a] if before[a][k] != after[a][k]]
    require(changed == [("IST095", "brand_id", None, "70d693fe-0f48-4333-a75d-e150ff24caa8")],
            "Effective v2 plan exceeds the one approved Zastava/Zastawa brand lookup amendment")
    baseline, baseline_sha = read_json("preflight-public-catalogue.json")
    audit, audit_sha = read_json("research-audit.json")
    techno, techno_sha = read_json("technopark-logo-public-verification.json")
    require(plan_sha == PLAN_SHA256 == ledger["publication_field_plan_sha256"], "Frozen final field plan changed")
    require(baseline_sha == BASELINE_SHA256 == ledger["public_baseline_sha256"], "Frozen public baseline changed")
    require(ledger["target_manufacturer_id"] == IST and ledger["target_owner_all_state_items_before"] == 0,
            "Expected existing IST identity and zero all-state preflight")
    require(baseline["total"] == 1247 and baseline["primary_media_reference_count"] == 1244,
            "Expected 1247/1244 frozen baseline")
    expected, mapping, media = ledger_targets(ledger, plan, media_plan)
    ids = set(mapping.values())
    result = {"schema": "IST150_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1", "started_at_utc": now(),
              "production_mutations": False, "cookies_or_authorization_used": False, "private_database_access": False,
              "signed_urls_persisted": False, "public_image_downloads_saved_to_disk": False,
              "input_sha256": {"plan": plan_sha, "baseline": baseline_sha, "ledger": ledger_sha,
                               "research_audit": audit_sha, "technopark_logo_verification": techno_sha, "sealed_v1_plan": v1_plan_sha,
                               "approved_media_plan": media_plan_sha, "sealed_v1_media_plan": v1_media_plan_sha,
                               "sealed_v2_media_plan": v2_media_plan_sha},
              "source_preservation": source_preservation(audit),
              "approved_v2_amendment": {"article": "IST095", "field": "brand_id", "old": None,
                   "new_existing_canonical_Zastawa_uuid": "70d693fe-0f48-4333-a75d-e150ff24caa8",
                   "all_other_150_catalogue_fields_unchanged": True},
              "request_receipts": [], "items": [],
              "coverage_limits": [
                  "Paginated HTTPS capture is not an atomic database snapshot; pagination endpoints are checked again.",
                  "Localized titles are public; item description fields and internal canonical names are not exposed by the anonymous API and need actual Owner UI evidence.",
                  "Public catalogue exposes gallery/detail derivatives, not authenticated thumbnails or original-media SHA. No thumbnail body hash or original PNG/WebP hash equality is claimed.",
                  "Old item preservation covers exactly the frozen public projection in both languages, including timestamps, metadata, and primary media bindings; it does not inspect a private database.",
                  "Known manufacturer detail fields/logo presence are compared. Only TechnoPark has a pre-baseline logo-body hash; unchanged original bytes of other old logos cannot be asserted anonymously from this baseline.",
                  "18 unresolved marque lookups intentionally keep brand null and the full marque in the localized title; this is not a missing title or an invented brand.",
              ]}
    live = {}
    projections = {}
    for locale in LOCALES:
        rows, receipts = paged("/items", locale=locale)
        result["request_receipts"].extend(receipts)
        live[locale] = {row["id"]: row for row in rows}
        projections[locale] = {row["id"]: item_projection(row) for row in rows}
        old_rows = baseline["items_ru" if locale == "ru" else "items"]
        old = {row["id"]: row for row in old_rows}
        require(len(rows) == 1247 + 150, "Final global public count must be 1397 in " + locale)
        require(set(live[locale]) - set(old) == ids and not set(old) - set(live[locale]),
                "Unexpected global added or removed UUIDs in " + locale)
        changes = [{"id": item_id, "fields": [key for key in old[item_id]
                    if old[item_id][key] != projections[locale][item_id][key]]}
                   for item_id in old if old[item_id] != projections[locale][item_id]]
        require(not changes, "Old public item fields/media bindings changed in " + locale)
        require({row["id"] for row in rows if row["manufacturer"]["id"] == IST} == ids,
                "Final IST manufacturer items differ from ledger in " + locale)
        expected_missing = set(baseline["missing_primary_item_ids"]) | {mapping[a] for a in expected if a not in media}
        actual_missing = {row["id"] for row in rows if row["primary_image"] is None}
        require(actual_missing == expected_missing, "Missing-primary item set differs from old three plus ledger-unillustrated IST cards")
        require(sum(row["primary_image"] is not None for row in rows) == 1244 + len(media),
                "Global primary-image reference count differs from ledger")
    result["global_public_census"] = {"status": "PASS", "is_atomic_database_snapshot": False,
        "total": 1397, "old_ids_preserved": 1247, "added_ids": sorted(ids),
        "old_item_projection_changed_fields": [], "both_locales_compared": list(LOCALES),
        "approved_media_plan_target_count": media_plan["target_count"],
        "primary_media_reference_count": 1244 + len(media), "new_illustrated_items": len(media),
        "new_unillustrated_items": 150 - len(media), "old_missing_primary_ids_preserved": baseline["missing_primary_item_ids"],
        "compared_old_fields": list(baseline["items"][0]),
        "items": sorted(projections["en"].values(), key=lambda row: row["id"]),
        "items_ru": sorted(projections["ru"].values(), key=lambda row: row["id"])}
    for article, expected_row in expected.items():
        item_id = mapping[article]
        rec = {"article": article, "item_id": item_id, "locales": {},
               "expected_media_id": media[article]["media_id"] if article in media else None}
        for locale in LOCALES:
            rec["locales"][locale] = check_item(live[locale][item_id], expected_row, article, item_id, media, locale)
        result["items"].append(rec)
    # Read every target detail in both languages, independently of list projections.
    detail_by_key = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        def read_detail(pair):
            article, locale = pair
            detail, receipt = get_json("/items/" + mapping[article], locale=locale)
            return article, locale, detail, receipt
        for article, locale, detail, receipt in pool.map(read_detail, [(a, loc) for a in expected for loc in LOCALES]):
            detail_by_key[(article, locale)] = detail
            check_item(detail, expected[article], article, mapping[article], media, locale)
            result["request_receipts"].append(receipt)
    # Keep full RU/EN detail checks above, but never consume their old media
    # grants. Refresh each chosen target immediately before its actual bodies.
    records_by_article = {record["article"]: record for record in result["items"]}
    for rec in result["items"]:
        article = rec["article"]
        if article not in media:
            rec["status"] = "PASS_CONFIRMED_CARD_WITHOUT_IMAGE"
    with ThreadPoolExecutor(max_workers=4) as pool:
        def read_bodies(article):
            return fresh_target_media_bodies(article, expected[article], mapping[article], media)
        for article, derivatives, receipts in pool.map(read_bodies, media):
            rec = records_by_article[article]
            rec["public_derivatives"] = derivatives
            rec["ledger_owner_ui_recorded_original_sha256"] = media[article]["sha256"]
            rec["original_sha_independently_exposed_by_anonymous_api"] = False
            rec["PNG_to_WebP_hash_equality_tested"] = False
            rec["media_grants_refreshed_and_consumed_just_in_time"] = True
            rec["status"] = "PASS_FIELDS_BINDING_AND_PUBLIC_GALLERY_DETAIL_BODIES"
            result["request_receipts"].extend(receipts)
    # Compare every known pre-existing maker in each locale. IST allows exactly
    # the declared descriptions, updated_at and derived item counts to change.
    maker_receipts = []
    known_pairs = [(d["locale"], d["manufacturer"]["id"]) for d in baseline["manufacturer_details_ru_en"]]
    old_makers = {(d["locale"], d["manufacturer"]["id"]): d for d in baseline["manufacturer_details_ru_en"]}
    current_makers = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        def read_maker(pair):
            locale, maker_id = pair
            detail, receipt = get_json("/manufacturers/" + maker_id, locale=locale)
            return pair, detail, receipt
        for pair, detail, receipt in pool.map(read_maker, known_pairs):
            locale, maker_id = pair
            row = maker_projection(detail["manufacturer"])
            old = old_makers[pair]["manufacturer"]
            changed = [key for key in old if old[key] != row[key]]
            if maker_id == IST:
                allowed = {"description", "updated_at", "item_count"}
                require(set(changed).issubset(allowed), "IST maker changed outside description/count/timestamp allowlist " + locale)
                require(row["description"] == ledger["manufacturer_update"]["description_" + locale],
                        "IST localized maker description differs from approved ledger")
                check_ist_maker_counts(detail, len(expected))
            else:
                require(not changed and detail["item_count"] == old_makers[pair]["item_count"],
                        "Pre-existing manufacturer stable fields changed outside IST")
            current_makers[pair] = detail["manufacturer"]
            maker_receipts.append({"locale": locale, "manufacturer_id": maker_id,
                                   "changed_fields": changed, "current": row, "item_count": detail["item_count"]})
            result["request_receipts"].append(receipt)
    generic_makers, recs = paged("/manufacturers")
    result["request_receipts"].extend(recs)
    require({row["id"] for row in generic_makers}
            == {row["id"] for row in baseline["generic_manufacturer_listing"]},
            "Generic public manufacturer UUID set changed")
    result["known_manufacturer_comparison"] = {"status": "PASS", "known_entity_count": len(baseline["manufacturers"]),
        "new_generic_public_manufacturer_ids": [], "generic_public_manufacturer_uuid_set_unchanged": True,
        "private_all_state_manufacturer_creation_audited": False,
        "IST_public_allowed_fields": ["description", "updated_at", "item_count"],
        "official_website_url": {"status": "NOT_EXPOSED_ANONYMOUS_API", "requires_owner_ui_readback": True,
                                 "expected": ledger["manufacturer_update"]["official_website_url"]}, "rows": maker_receipts}
    expected_logo = {row["locale"]: row["public_logo"]["sha256"] for row in techno["locales"]}
    require(techno["status"] == "PASS" and set(expected_logo) == set(LOCALES), "TechnoPark pre-baseline logo receipt incomplete")
    logo_variants = {}
    for locale in LOCALES:
        maker = current_makers[(locale, TECHNOPARK)]
        require(bool(maker["logo_url"]), "TechnoPark authorized logo disappeared")
        image = inspect_image(maker["logo_url"], label="TechnoPark logo " + locale,
                              expected_dimensions=(960, 640), require_transparency=True)
        require(image["sha256"] == expected_logo[locale], "TechnoPark authorized public logo bytes changed after baseline")
        logo_variants[locale] = image
    result["technopark_authorized_logo_unchanged_since_baseline"] = {"status": "PASS", "locales": logo_variants}
    brands, recs = paged("/brands")
    result["request_receipts"].extend(recs)
    scales, recs = paged("/scales")
    result["request_receipts"].extend(recs)
    require(sorted(brands, key=lambda row: row["id"]) == sorted(baseline["brands"], key=lambda row: row["id"]),
            "Published canonical brand lookup changed")
    require(sorted(scales, key=lambda row: row["id"]) == sorted(baseline["scales"], key=lambda row: row["id"]),
            "Scale lookup changed")
    # Refuse an apparent PASS if Owner UI work continued after the frozen read.
    require(digest((WORK / "production-mutation-ledger.json").read_bytes()) == ledger_sha,
            "Root ledger changed while verification ran; capture again after publication completes")
    require(digest((WORK / "publication-plan.json").read_bytes()) == PLAN_SHA256,
            "Frozen plan changed while verification ran")
    require(digest((WORK / "media-upload-plan.json").read_bytes()) == MEDIA_PLAN_SHA256,
            "Frozen approved media plan changed while verification ran")
    result.update(status="PASS_PUBLIC_SCOPE", completed_at_utc=now(), verified_published_items=150,
                  new_illustrated_items=len(media), new_unillustrated_items=150-len(media),
                  missing_brand_lookup_rows=sum(r["catalogue_fields"]["brand_id"] is None for r in expected.values()),
                  item_descriptions={"status": "NOT_EXPOSED_PUBLIC_API", "requires_actual_owner_ui_witness": True},
                  thumbnail_derivatives={"status": "NOT_EXPOSED_ANONYMOUS_CATALOGUE_API", "bodies_decoded": False},
                  generation_calls=0, brand_and_scale_lookups_unchanged=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="New receipt path inside this work directory")
    args = parser.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = (args.output or WORK / ("final-public-verification-" + stamp + ".json")).resolve()
    if not output.is_relative_to(WORK) or output.exists():
        parser.error("Output must be a NEW path inside the IST work directory")
    try:
        result = verify()
    except VerificationFailure as error:
        result = {"schema": "IST150_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1", "status": "FAILED",
                  "at_utc": now(), "error": str(error), "production_mutations": False, "signed_urls_persisted": False}
    except BaseException as error:
        result = {"schema": "IST150_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1", "status": "FAILED",
                  "at_utc": now(), "error_type": type(error).__name__,
                  "error": "Unexpected verification error; URL and response omitted",
                  "production_mutations": False, "signed_urls_persisted": False}
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "receipt": str(output),
                      "receipt_sha256": digest(output.read_bytes()),
                      "verified_published_items": result.get("verified_published_items"),
                      "new_illustrated_items": result.get("new_illustrated_items"),
                      "error": result.get("error")}, ensure_ascii=False))
    return 1 if result["status"] == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
