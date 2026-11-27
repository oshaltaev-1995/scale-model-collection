#!/usr/bin/env python3
"""DiP final anonymous verification; exact225cards/17bindings/7masters are bound.

Root runs the network capture after independent review of these sealed inputs.
Only HTTPS GET; no auth/cookies/private DB/browser/uploads/generation/mutations.
Signed grants stay in memory; only a NEW local receipt can be written.
The public DTO does not expose item descriptions or original media SHA: separate
actual Owner witnesses remain required for those authoring fields.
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
DIP = "082e239a-3f2d-5c4a-944a-3aa6a6cc16a0"
ARCHIVE_SHA256 = "2ee8813dbec8c444e05575ed76fa06b0ec12d6e7829a112aade808e289b793e4"
# Exact final cohort sealed by root before any anonymous capture.
FINAL_INPUTS_BOUND = True
LEDGER_SHA256 = "4144e91603ba56ff22c7c8a1aa9ea20b2e3a96e5abad7351c9d1a72bc1e8590c"
FINAL_OWNER_FILENAME = "owner-final225-readback.json"
FINAL_OWNER_SHA256 = "d83a49d83dd20c3e35758f1204ed6441413c289a6dae8cab306684cee90889e4"
FINAL_MEDIA_PLAN_SHA256 = "7baa4adfd730420d464c7cdc12dc55e49dc2bf82117c578d470b9993cc52ffbf"
BASELINE_SHA256 = "592d584fc4d355516c80891d3affbc234f911d68d3a4cc86de77a54922cf7b22"
SEALED_BATCHES = {
    "publication-plan-batch-01.json": {
        "sha256": "4b32ad0e77b9fa7bdd5ab91dba8c1e08e745b6a71f776b26e87e10077623f667",
        "count": 11
    },
    "publication-plan-batch-02.json": {
        "sha256": "d3736111f899d36c98b553c330ee36cad347e975d43e09d5926da5020d2c0dc8",
        "count": 2
    },
    "publication-plan-batch-03.json": {
        "sha256": "ff0e4f67a2421ee31cd53d965fc851efe76b89a8c26ebffdd70882286a324b9f",
        "count": 21
    },
    "publication-plan-batch-04.json": {
        "sha256": "3b38ab125fc8678986ce3b98223c26aaa8a2a4d6b61b744f74bb5cb717b316b0",
        "count": 24
    },
    "publication-plan-batch-05.json": {
        "sha256": "5df99db339bcff5eb3461c0e58f16fb318103619ca44927bf8c60503baeff614",
        "count": 22
    },
    "publication-plan-batch-06.json": {
        "sha256": "a8e7f00575c4e319d856290fc94428fdd43db2e0b9013fb5bf38f4fc0bcf8ed2",
        "count": 18
    },
    "publication-plan-batch-07.json": {
        "sha256": "3b96e48a0bddc4e3e8cdd9832b36db9290d8dcf02779df237161893c4d7ea464",
        "count": 23
    },
    "publication-plan-batch-08.json": {
        "sha256": "ab608aa85ef1c1dc30727408c5f1fa9c191a5a8ede7db6d887100126bfd6842b",
        "count": 4
    },
    "publication-plan-batch-09.json": {
        "sha256": "b2fe98a0976f4432f5eff980c4d9a8aedf2d4eb868802dc2793d658828c72795",
        "count": 21
    },
    "publication-plan-batch-10.json": {
        "sha256": "c64fb5d6ba0f05703770f08144cdc2e177e9bffe2407ff2cf036f59889b08780",
        "count": 20
    },
    "publication-plan-batch-11.json": {
        "sha256": "5eb6cc9e5cf4e3cb5f2dae4052a785c6f4fc5a9cc5fe616ee4df62084dd0b6f1",
        "count": 23
    },
    "publication-plan-batch-12.json": {
        "sha256": "8a6954a342b63d737c3f1c2d2c5e3315385e9b1e22d1cec44f1605a0ca680f47",
        "count": 15
    },
    "publication-plan-batch-90.json": {
        "sha256": "a6d6cc596875802e5bbbad8596990c801a75f37cec71e51e2e4fdd513792248f",
        "count": 6
    },
    "publication-plan-batch-91.json": {
        "sha256": "c6247392315114ac76648ce63d8aa09efc5f888e912ac4b911361099301a8507",
        "count": 15
    },
    "publication-plan-batch-92.json": {
        "sha256": "4cd4d55f5421b4b65feab85f4320f94dbd7990f9af6c752f751dc1bf95d5232c",
        "count": 3
    }
}
SCOPE_AMENDMENT_SHA256 = "46f4f6daf09882a975a3ee513ccdc52c3eb293be92e98d434e66d7a3c7c8cb71"
COUNTERPROOF_SHA256 = "d77085080c7fa37d5c08b8b04934733c47843f508910a27109850b9cfffc9808"
NARROW_ADOPTION_SHA256 = "b7c52972554b4af13d21da3388d65746df7987434fdca09f6cb43abeeca40fec"
NARROW_DECISION_SHA256 = "9667d71ef873c8724931e6b3a66b93201a7bd56bdceaa1d9e2e2bc387c4960ce"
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
        "User-Agent": "OMA-Authorized-Anonymous-DiP-Final-Readback/1.0",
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
    """Exact stable projection used by the frozen DiP baseline; excludes grants."""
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


def guard_final_inputs():
    """Reject missing final input pins before any public HTTP request."""
    require(FINAL_INPUTS_BOUND is True and isinstance(BASELINE_SHA256, str)
            and len(BASELINE_SHA256) == 64 and bool(SEALED_BATCHES)
            and isinstance(LEDGER_SHA256, str) and len(LEDGER_SHA256) == 64,
            "Final actual DiP baseline and sealed cohort are not yet bound; network capture refused")


def scope_exclusions(documents, amendment):
    """Only the exact root amendment can narrow the sealed announced-only batch."""
    require(isinstance(amendment, tuple) and len(amendment) == 2,
            "Exact root publication scope amendment required")
    doc, sha = amendment
    require(sha == SCOPE_AMENDMENT_SHA256
            and doc["status"] == "ROOT_ADOPTED_FACTUAL_EXCLUSIONS_BEFORE_PUBLICATION"
            and doc["none_of_excluded_rows_ever_published_by_root"] is True
            and doc["original_sealed_batch_unchanged"] is True
            and doc["no_other_approved_row_changed"] is True,
            "Root exclusion amendment hash/status differs")
    affected = doc["affected_batch"]
    name = "publication-plan-batch-08.json"
    require(affected["filename"] == name and name in documents
            and affected["original_sha256"] == documents[name][1]
            and affected["original_count"] == 4 and affected["effective_count"] == 1
            and affected["include_candidate_ids"] == ["DIP-113040"]
            and affected["exclude_candidate_ids"] == ["DIP-101222", "DIP-101223", "DIP-101234"],
            "Only the three exact announced-only ZIM exclusions are authorized")
    require({row["candidate_id"] for row in documents[name][0]["rows"]}
            == set(affected["include_candidate_ids"] + affected["exclude_candidate_ids"]),
            "Actual original batch08 membership differs")
    return set(affected["exclude_candidate_ids"])


def catalogue_scope(ledger, documents, amendment=None):
    require(ledger.get("publication_scope_sealed") is True
            and ledger.get("state") in ("ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION",
                                       "COMPLETE_PRODUCTION_PUBLIC_SCOPE_VERIFIED"),
            "Root must finish and seal the actual complete publication scope")
    require(ledger["baseline_sha256"] == BASELINE_SHA256
            and ledger["manufacturer"]["id"] == DIP, "Wrong frozen baseline or existing DiP UUID")
    declared = ledger["publication_batches"]
    names = [row["filename"] for row in declared]
    require(len(set(names)) == len(names) and set(names) == set(documents) == set(SEALED_BATCHES),
            "Final batch inventory differs from pinned exact files")
    excluded = scope_exclusions(documents, amendment) if "publication-plan-batch-08.json" in documents else set()
    expected, batch_by_candidate = {}, {}
    for ref in declared:
        name = ref["filename"]
        require(re.fullmatch(r"publication-plan-batch-[0-9]{2}\.json", name) is not None,
                "Unrecognized publication batch filename")
        doc, sha = documents[name]
        require(sha == ref["sha256"] == SEALED_BATCHES[name]["sha256"]
                and doc["count"] == ref["count"] == SEALED_BATCHES[name]["count"] == len(doc["rows"])
                and doc["status"].startswith("SEALED_") and bool(doc["sealed_at_utc"]),
                "Immutable batch hash/count/seal differs")
        require(doc["manufacturer_id"] == DIP and doc["frozen_public_baseline_sha256"] == BASELINE_SHA256
                and doc["source_archive_sha256"] == ARCHIVE_SHA256, "Actual batch source identity differs")
        if name == "publication-plan-batch-92.json":
            require(doc["root_adoption"] == {"path": "root-narrow-identity-adoption.json", "sha256": NARROW_ADOPTION_SHA256}
                    and {row["candidate_id"] for row in doc["rows"]}
                    == {"DIP-110202", "DIP-165111", "DIP-221706"},
                    "Exact root-adopted narrow physical release scope differs")
        for row in doc["rows"]:
            candidate = row["candidate_id"]
            if candidate in excluded:
                require(name == "publication-plan-batch-08.json", "Excluded identity moved to another batch")
                continue
            require(candidate not in expected and row["proposed_action"] == "CREATE"
                    and row["existing_uuid"] is None, "Unknown action or duplicate/new-existing candidate")
            require(row["catalogue_fields"]["manufacturer_id"] == DIP
                    and row["new_generation_allowed"] is False, "Wrong candidate maker or generation scope")
            wanted = row["catalogue_fields"]
            require(all(wanted[key] is None for key in ("series_id", "issue_number", "release_date",
                    "prototype_production_years", "prototype_production_years_source")),
                    "Unapproved typed series/issue/date/year span")
            expected[candidate] = row
            batch_by_candidate[candidate] = int(name[-7:-5])
    require(len(expected) == ledger["approved_item_count"] > 0, "Exact approved actual cohort count differs")
    actual = ledger["new_items"]
    require(isinstance(actual, list) and len(actual) == len(expected),
            "Root actual publication ledger is partial or has extra records")
    mapping = {}
    for row in actual:
        candidate = row["candidate_id"]
        require(candidate in expected and candidate not in mapping and row["state"] == "published"
                and row["batch"] == batch_by_candidate[candidate], "Unexpected, duplicate or unpublished target")
        require(row["comparison_code_key"] == expected[candidate]["comparison_code_key_not_factory_article"],
                "Actual comparison code differs from sealed candidate")
        require(isinstance(row["id"], str) and re.fullmatch(r"[0-9a-f-]{36}", row["id"]) is not None,
                "Actual target UUID missing")
        mapping[candidate] = row["id"]
    require(len(set(mapping.values())) == len(mapping), "Actual target UUID repeats")
    require(ledger["generation_calls"] == 0 and ledger["code_deployment"] is False
            and ledger["direct_database_mutation"] is False, "Unexpected generation/deployment/database mutation")
    return expected, mapping


def media_scope(ledger, expected, mapping, media_plan):
    """0 or N fully reviewed exact native PNGs; partial N must never become 0."""
    approved_ref = ledger["approved_media_plan"]
    actual_by_article = ledger["media"]
    require(isinstance(actual_by_article, dict), "Actual per-article media registration dictionary required")
    if approved_ref["target_count"] == 0:
        require(actual_by_article == {} and media_plan is None and approved_ref["path"] is None
                and approved_ref["sha256"] is None, "Explicit zero-image scope conflicts with media evidence")
        return {}, []
    require(isinstance(media_plan, dict) and isinstance(media_plan["rows"], list),
            "Pinned approved nonzero media plan required")
    rows = media_plan["rows"]
    approved = {"DIP-" + row["article_as_source"]: row for row in rows}
    media = {"DIP-" + article: row for article, row in actual_by_article.items()}
    require(len(approved) == len(rows) == media_plan["target_articles"] == approved_ref["target_count"],
            "Exact media plan count differs or duplicate targets exist")
    require(set(approved).issubset(expected) and set(media) == set(approved),
            "Actual media registrations are incomplete, extra or outside the new cohort")
    require(len({row["source_original_sha256"] for row in rows}) == media_plan["unique_originals"]
            == approved_ref["unique_original_sha_count"], "Unique native master count differs")
    require(media_plan["generation_calls"] == 0 and media_plan["baseline_sha256"] == BASELINE_SHA256,
            "Wrong media baseline or unexpected generation")
    require(len({row["media_id"] for row in media.values()}) == len(media), "Registered target media UUID repeats")
    local_proofs = []
    inspected = {}
    for candidate, actual in media.items():
        approved_row = approved[candidate]
        require(actual["article"] == approved_row["article_as_source"] == candidate.removeprefix("DIP-")
                and actual["state"] == "published"
                and actual["target_item_id"] == approved_row["target_actual_uuid"] == mapping[candidate],
                "Media target UUID/state differs")
        for key in ("source_item_id", "source_media_id", "source_original_sha256"):
            require(actual[key] == approved_row[key], "Actual media registration differs from approved lineage/scope")
        require(actual["original_sha256"] == approved_row["source_original_sha256"]
                and actual["actual_owner_original_sha_witness"] is True,
                "Actual Owner original-SHA witness absent or different")
        require(approved_row["content_kind"] == "prototype_illustration"
                and approved_row["prototype_granularity"] == "base_vehicle"
                and approved_row["rights_basis"] == "generated", "Honest accepted prototype/base_vehicle scope required")
        require(approved_row["new_generation_allowed"] is False,
                "Unexpected source generation allowance")
        # Actual ledger records registration identity and original-SHA witness;
        # public DTO independently verifies the planned classification below.
        media[candidate] = {**actual, "content_kind": approved_row["content_kind"],
                            "prototype_granularity": approved_row["prototype_granularity"]}
        path = Path(approved_row["upload_path"])
        if path not in inspected:
            raw = path.read_bytes()
            require(digest(raw) == approved_row["source_original_sha256"]
                    and len(raw) == approved_row["byte_size"], "Retained native master SHA/size differs")
            with Image.open(BytesIO(raw)) as image:
                image.load()
                require(image.format == "PNG" and image.size == (1536, 1024)
                        and image.convert("RGBA").getchannel("A").getextrema() == (255, 255),
                        "Expected actual opaque native1536x1024PNG")
            inspected[path] = digest(raw)
            local_proofs.append({"source_original_sha256": digest(raw), "bytes": len(raw),
                                 "format": "PNG", "dimensions": [1536, 1024], "opaque": True,
                                 "current_transformations": []})
        require(inspected[path] == approved_row["source_original_sha256"], "One path ambiguously binds multiple native hashes")
    return media, local_proofs


def check_item(row, expected, candidate, item_id, media, locale):
    wanted = expected["catalogue_fields"]
    require(row["id"] == item_id and row["manufacturer"]["id"] == DIP, "New item identity differs")
    require(row["name"] == wanted["display_name_" + locale], "New localized public title differs")
    for key in ("article_number", "issue_number", "prototype_model", "prototype_production_years",
                "colour_name", "release_date"):
        require(field(row, key, candidate) == wanted[key], "New public plan field differs: " + key)
    require(row["series"] is None and wanted["series_id"] is None
            and row["merged_into_id"] is None and row["merged_at"] is None, "Unexpected series/merge")
    require(sorted(row["aliases"]) == sorted(wanted["aliases"]), "New aliases differ")
    brand, scale = row["brand"], row["scale"]
    require((brand["id"] if brand else None) == wanted["brand_id"], "New brand UUID/null differs")
    require(scale and scale["id"] == wanted["scale_id"] and scale["denominator"] == 43
            and scale["display_name"] == "1:43", "New scale differs")
    image = field(row, "primary_image", candidate)
    if candidate not in media:
        require(image is None, "Unplanned new primary media binding")
    else:
        require(image and image["media_id"] == media[candidate]["media_id"]
                and image["media_type"] == "image/webp"
                and image["content_kind"] == media[candidate]["content_kind"]
                and image["prototype_granularity"] == media[candidate]["prototype_granularity"],
                "New actual media UUID/scope differs")
    return {"status": "PASS", "name": row["name"], "article_number": row["article_number"],
            "prototype_model": row["prototype_model"], "colour_name": row["colour_name"],
            "brand_id": brand["id"] if brand else None, "scale_id": scale["id"],
            "primary_media_id": image["media_id"] if image else None}


def fresh_target_media(candidate, expected, item_id, media):
    """Never consume the potentially expired grants from the global census."""
    # API q searches title/prototype/article. Always select the exact actual UUID.
    query = expected["catalogue_fields"]["article_number"] or expected["catalogue_fields"]["display_name_en"]
    page, gallery_rec = get_json("/items", locale="en", params={
        "manufacturer_id": DIP, "q": query, "page": 1, "page_size": 100})
    rows = [row for row in page["items"] if row["id"] == item_id]
    require(len(rows) == 1, "Fresh scoped gallery query did not uniquely return target UUID")
    gallery = rows[0]
    check_item(gallery, expected, candidate, item_id, media, "en")
    image = gallery["primary_image"]
    require((image["width"], image["height"]) == (960, 640), "Native3to2gallery metadata differs")
    gallery_body = inspect_image(image["url"], label="Fresh DiP gallery", expected_dimensions=(960, 640))
    detail, detail_rec = get_json("/items/" + item_id, locale="en")
    check_item(detail, expected, candidate, item_id, media, "en")
    image = detail["primary_image"]
    require((image["width"], image["height"]) == (1536, 1024), "Native3to2detail metadata differs")
    detail_body = inspect_image(image["url"], label="Fresh DiP detail", expected_dimensions=(1536, 1024))
    return candidate, {"gallery": gallery_body, "detail": detail_body}, [gallery_rec, detail_rec]


def source_preservation():
    audit, audit_sha = read_json("research-intake-audit.json")
    raw = Path(audit["source_archive"]).read_bytes()
    require(digest(raw) == audit["source_archive_sha256"] == ARCHIVE_SHA256, "Original DiP source archive changed")
    with zipfile.ZipFile(BytesIO(raw)) as package:
        names = package.namelist()
        manifests = [name for name in names if name.endswith("MANIFEST.sha256")]
        require(len(manifests) == 1, "Exactly one original source checksum inventory required")
        prefix = manifests[0][:-len("MANIFEST.sha256")]
        count = 0
        for line in package.read(manifests[0]).decode("utf-8-sig").splitlines():
            if not line.strip():
                continue
            sha, name = line.split(maxsplit=1)
            member = prefix + name.lstrip("*").strip()
            require(member in names and digest(package.read(member)) == sha, "Original DiP member checksum differs")
            count += 1
        require(count == audit["declared_checksum_count"] == 11, "Expected all11original declared checksums")
    return {"source_archive_sha256": ARCHIVE_SHA256, "original_archive_unchanged": True,
            "declared_member_checksums_recomputed": count, "all_11_original_checksums": "PASS",
            "archive_builder_code_executed": False, "intake_audit_sha256": audit_sha}


def owner_field_witnesses(ledger, mapping, receipts, expected=None):
    """Bind actual Owner readbacks for fields absent from anonymous DTOs."""
    refs = ledger["owner_field_readbacks"]
    require(isinstance(refs, list) and refs, "Complete actual Owner field-readback evidence required")
    require(len({ref["path"] for ref in refs}) == len(refs) == len(receipts),
            "Duplicate or missing Owner readback receipt")
    required_fields = {"manufacturer_id", "name", "display_name_ru", "display_name_en",
                       "description_ru", "description_en", "article_number", "prototype_model",
                       "colour_name", "series_id", "issue_number", "prototype_production_years",
                       "prototype_production_years_source", "release_date", "editorial_state"}
    covered = set()
    recomputed_projection_receipts = []
    for ref in refs:
        name = ref["path"]
        require(name == FINAL_OWNER_FILENAME or re.fullmatch(r"owner-readback-[a-zA-Z0-9-]+\.json", name) is not None,
                "Unexpected Owner readback evidence filename")
        doc, sha = receipts[name]
        if name == FINAL_OWNER_FILENAME:
            require(sha == FINAL_OWNER_SHA256 and doc["all225published"] is True
                    and doc["exact_fields_checked"] == 225
                    and doc["source_plan_sha256"] == {n: ref["sha256"] for n, ref in SEALED_BATCHES.items()}
                    and doc["scope_amendment_sha256"] == SCOPE_AMENDMENT_SHA256,
                    "Exact final225Owner receipt/source inventory changed")
        require(sha == ref["sha256"] and doc["actual_browser_authenticated_GET"] is True
                and doc["mismatches"] == [] and required_fields.issubset(doc["checked_fields"]),
                "Actual exact Owner field witness failed or omitted localized authoring fields")
        ids = doc["UUIDs"]
        require(isinstance(ids, list) and len(ids) == len(set(ids)) == doc["exact_fields_checked"]
                and set(ids).issubset(mapping.values()), "Owner witness UUID/count/scope differs")
        if "actual_owner_projection_sha256" in doc:
            require(isinstance(expected, dict), "Exact sealed fields required for Owner projection hash")
            inverse = {item_id: candidate for candidate, item_id in mapping.items()}
            vectors = []
            for item_id in sorted(ids):
                values = {**expected[inverse[item_id]]["catalogue_fields"],
                          "display_order": 0, "editorial_state": "published"}
                require(set(doc["checked_fields"]).issubset(values), "Unknown actual Owner projected field")
                vectors.append([item_id, *[values[key] for key in doc["checked_fields"]]])
            exact_hash = digest(json.dumps(vectors, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
            require(exact_hash == doc["actual_owner_projection_sha256"]
                    == doc["expected_exact_sealed_plan_projection_sha256"],
                    "Actual Owner projection differs from independently recomputed sealed fields/UUIDs")
            recomputed_projection_receipts.append({"path": name, "sha256": exact_hash, "targets": len(ids)})
        covered.update(ids)
    require(covered == set(mapping.values()), "Owner localized descriptions/canonical-name coverage incomplete")
    return {"status": "PASS_BOUND_ACTUAL_OWNER_READBACKS", "unique_target_ids": len(covered),
            "fields": sorted(required_fields), "receipts": refs,
            "owner_projection_hashes_independently_recomputed": recomputed_projection_receipts,
            "independently_exposed_anonymously": False}


def manufacturer_update(ledger):
    actual = ledger["manufacturer"]
    require(actual["id"] == DIP and actual["created_this_task"] is False
            and actual["description_updated_via_actual_owner_ui"] is True,
            "Actual existing DiP maker Owner authoring witness missing")
    return {key: actual[key] for key in ("display_name_ru", "display_name_en",
                                        "description_ru", "description_en", "is_catalogue_placeholder")}


def old_preservation(baseline, projections, ids, locale):
    old = {row["id"]: row for row in baseline["items_ru" if locale == "ru" else "items"]}
    require(set(projections) - set(old) == ids and not set(old) - set(projections),
            "Unexpected global added or removed UUIDs in " + locale)
    require(all(projections[item_id] == row for item_id, row in old.items()),
            "Old public fields/timestamps/media bindings changed in " + locale)
    return old


def verify():
    # The exact final root ledger and immutable source inputs are pinned.
    guard_final_inputs()
    ledger, ledger_sha = read_json("production-mutation-ledger.json")
    require(ledger_sha == LEDGER_SHA256, "Exact final root publication/media/Owner scope ledger changed")
    ledger_snapshot, ledger_snapshot_sha = read_json("production-mutation-ledger-at-final-verification.json")
    require(ledger_snapshot_sha == ledger_sha, "Immutable at-final root ledger snapshot differs")
    baseline, baseline_sha = read_json("preflight-public-catalogue.json")
    require(baseline_sha == BASELINE_SHA256 and baseline["total"] == 1464
            and baseline["primary_media_reference_count"] == 1307
            and len(baseline["manufacturers"]) == 14 and len(baseline["brands"]) == 50
            and len(baseline["scales"]) == 1, "Expected exact fresh1464/1307/14baseline and50brands/1scale")
    documents = {name: read_json(name) for name in SEALED_BATCHES}
    require({p.name for p in WORK.glob("publication-plan-batch-*.json")} == set(documents),
            "Undeclared extra publication batch file")
    amendment, amendment_sha = read_json("publication-scope-amendment.json")
    counterproof, counterproof_sha = read_json("three-ZIM-preorder-current-decision.json")
    require(counterproof_sha == COUNTERPROOF_SHA256, "Bound actual future-release counterproof changed")
    narrow_adoption, narrow_adoption_sha = read_json("root-narrow-identity-adoption.json")
    narrow_decision, narrow_decision_sha = read_json("narrow-three-identity-decisions.json")
    require(narrow_adoption_sha == NARROW_ADOPTION_SHA256 and narrow_decision_sha == NARROW_DECISION_SHA256
            and narrow_adoption["decision_sha256"] == narrow_decision_sha,
            "Bound narrow physical-release root adoption/evidence changed")
    expected, mapping = catalogue_scope(ledger, documents, (amendment, amendment_sha))
    count, ids = len(expected), set(mapping.values())
    require(not ids.intersection(row["id"] for row in baseline["items"]), "New target UUID overlaps baseline")
    media_ref = ledger["approved_media_plan"]
    require(media_ref == {"path": "media-upload-plan.json", "sha256": FINAL_MEDIA_PLAN_SHA256,
                         "target_count": 17, "unique_original_sha_count": 7},
            "Exact final17target/7native media scope differs")
    if media_ref["target_count"]:
        require(media_ref["path"] == "media-upload-plan.json", "Expected scoped approved media-plan filename")
        media_plan, media_sha = read_json(media_ref["path"])
        require(media_sha == media_ref["sha256"], "Approved exact media plan hash differs")
    else:
        media_plan, media_sha = None, None
    media, native_proofs = media_scope(ledger, expected, mapping, media_plan)
    require(ledger["owner_field_readbacks"] == [{"path": FINAL_OWNER_FILENAME, "sha256": FINAL_OWNER_SHA256}],
            "Exact complete final225Owner receipt reference required")
    owner_receipts = {ref["path"]: read_json(ref["path"]) for ref in ledger["owner_field_readbacks"]}
    owner_proof = owner_field_witnesses(ledger, mapping, owner_receipts, expected)
    logo_before, logo_before_sha = read_json("preflight-dip-logo-public-bodies.json")
    require(logo_before_sha == "4289d19d3c2040992e9b545fed70cd232970b730f27f144fad2504b69dba2f50"
            and logo_before["status"] == "PASS_EXISTING_PUBLIC_BODIES_CAPTURED"
            and logo_before["maker_id"] == DIP, "Frozen existing DiP logo body witness differs")
    old_logo = {row["locale"]: row for row in logo_before["locales"]}
    require(set(old_logo) == set(LOCALES), "Both old DiP logo locale body witnesses required")
    # No replacement is assumed: an explicit later root request needs a separately
    # reviewed source/code-derived expected logo proof, as in the Classicbus fix.
    require(ledger["logo"]["action"] == "PRESERVE_EXISTING"
            and ledger["logo"]["preflight_public_body_sha256"] == "8b033c178b730bac32096ded880bc7637605d3bee61f67d66791f618f366513e"
            and ledger["logo"]["dimensions"] == [960, 632] and ledger["logo"]["uploads"] == 0,
            "Actual preserved existing DiP logo policy/witness differs")
    result = {"schema": "DIP_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1", "started_at_utc": now(),
        "production_mutations": False, "cookies_or_authorization_used": False, "private_database_access": False,
        "signed_urls_persisted": False, "public_image_downloads_saved_to_disk": False,
        "input_sha256": {"baseline": baseline_sha, "ledger": ledger_sha,
            "at_final_ledger_snapshot": ledger_snapshot_sha,
            "batches": {name: sha for name, (_, sha) in documents.items()},
            "approved_media_plan": media_sha, "old_DiP_logo_public_bodies": logo_before_sha,
            "scope_amendment": amendment_sha, "future_release_counterproof": counterproof_sha,
            "narrow_release_adoption": narrow_adoption_sha, "narrow_release_decisions": narrow_decision_sha},
        "source_preservation": source_preservation(), "native_master_checks": native_proofs,
        "actual_owner_authoring_field_readbacks": owner_proof,
        "request_receipts": [], "items": [], "coverage_limits": [
            "Paginated HTTPS capture is not an atomic private database snapshot; first pages are checked again.",
            "Item descriptions/internal canonical names and original media SHA are not exposed anonymously; actual Owner UI witnesses remain necessary.",
            "Original donor SHA lineage uses retained historical Owner records or guarded successful publication events; current anonymous donor UUID binding does not expose original SHA.",
            "Old preservation covers exact frozen RU/EN public projections including timestamps and primary media bindings.",
            "Existing known maker fields/logo presence are compared; only DiP logo has a bound preflight byte witness here.",
            "Generic listing plus published item maker IDs and frozen known IDs do not enumerate empty grouped/private makers.",
            "Public gallery/detail WebP hashes are not compared with original PNG hashes. Authenticated thumbnail body checks are outside this anonymous scope.",
        ]}
    live, projections = {}, {}
    for locale in LOCALES:
        rows, recs = paged("/items", locale=locale)
        result["request_receipts"].extend(recs)
        live[locale] = {row["id"]: row for row in rows}
        projections[locale] = {row["id"]: item_projection(row) for row in rows}
        require(len(rows) == baseline["total"] + count, "Final public item count differs in " + locale)
        old_preservation(baseline, projections[locale], ids, locale)
        require({row["id"] for row in rows if row["manufacturer"]["id"] == DIP} == ids,
                "Actual DiP published item UUID set differs")
        expected_missing = set(baseline["missing_primary_item_ids"]) | {mapping[c] for c in expected if c not in media}
        require({row["id"] for row in rows if row["primary_image"] is None} == expected_missing,
                "Final missing-image item set differs")
        require(sum(row["primary_image"] is not None for row in rows) == 1307 + len(media),
                "Final primary-media reference count differs")
    records = {}
    for candidate, row in expected.items():
        records[candidate] = {"candidate_id": candidate, "item_id": mapping[candidate], "locales": {
            loc: check_item(live[loc][mapping[candidate]], row, candidate, mapping[candidate], media, loc) for loc in LOCALES}}
        result["items"].append(records[candidate])
    with ThreadPoolExecutor(max_workers=4) as pool:
        def read_detail(pair):
            candidate, locale = pair
            detail, rec = get_json("/items/" + mapping[candidate], locale=locale)
            check_item(detail, expected[candidate], candidate, mapping[candidate], media, locale)
            image = detail["primary_image"]
            if image:
                require(image["width"] == 1536 and image["height"] == 1024, "Target detail derivative metadata differs")
            # Detail primary dimension differs from gallery; compare all remaining fields.
            current = item_projection(detail)
            gallery = projections[locale][mapping[candidate]]
            require({k: val for k, val in current.items() if k != "primary_image"}
                    == {k: val for k, val in gallery.items() if k != "primary_image"},
                    "New detail/list stable public fields differ")
            return rec
        for rec in pool.map(read_detail, [(c, loc) for c in expected for loc in LOCALES]):
            result["request_receipts"].append(rec)
    with ThreadPoolExecutor(max_workers=4) as pool:
        def read_media(candidate):
            return fresh_target_media(candidate, expected[candidate], mapping[candidate], media)
        for candidate, derivatives, recs in pool.map(read_media, media):
            records[candidate]["actual_public_derivatives"] = derivatives
            records[candidate]["owner_recorded_original_sha256"] = media[candidate]["original_sha256"]
            records[candidate]["original_sha_independently_exposed_anonymously"] = False
            records[candidate]["grants_refreshed_and_consumed_immediately"] = True
            result["request_receipts"].extend(recs)
    old_makers = {(r["locale"], r["manufacturer"]["id"]): r for r in baseline["manufacturer_details_ru_en"]}
    require({mid for _, mid in old_makers} == {r["id"] for r in baseline["manufacturers"]},
            "Baseline maker detail inventory differs")
    maker_checks, logo_bodies = [], {}
    update = manufacturer_update(ledger)
    update_keys = {"display_name_ru", "display_name_en", "description_ru", "description_en",
                   "is_catalogue_placeholder", "official_website_url"}
    require(set(update).issubset(update_keys), "Unreviewed maker-update contract fields")
    for (locale, mid), old in old_makers.items():
        detail, rec = get_json("/manufacturers/" + mid, locale=locale)
        result["request_receipts"].append(rec)
        current = maker_projection(detail["manufacturer"])
        before = old["manufacturer"]
        if mid != DIP:
            require(current == before and detail["item_count"] == old["item_count"],
                    "Pre-existing other maker public fields changed")
        else:
            allowed = set()
            for key in ("description", "display_name"):
                approved_key = key + "_" + locale
                if approved_key in update:
                    allowed.add(key)
                    require(current[key] == update[approved_key], "Actual approved localized DiP maker field differs")
                    if key == "display_name":
                        allowed.add("name")
                        require(current["name"] == update[approved_key], "Localized DiP maker name differs")
            if "is_catalogue_placeholder" in update:
                allowed.add("is_catalogue_placeholder")
                require(current["is_catalogue_placeholder"] == update["is_catalogue_placeholder"],
                        "Actual approved placeholder state differs")
            if update:
                allowed.add("updated_at")
            require(all(current[k] == val for k, val in before.items() if k not in allowed),
                    "Existing DiP maker changed outside exact approved fields")
            # Nested item_count stays DTO default0; authoritative count is top-level.
            require(detail["item_count"] == count and detail["series"] == [],
                    "DiP authoritative item count or actual series differs")
            require(bool(detail["manufacturer"]["logo_url"]), "Existing DiP logo disappeared")
            # Fresh maker grant consumed immediately; no3:2assumption for logos.
            logo_bodies[locale] = inspect_image(detail["manufacturer"]["logo_url"], label="Preserved DiP logo " + locale,
                expected_dimensions=old_logo[locale]["dimensions"], require_transparency=True)
            require(logo_bodies[locale]["sha256"] == old_logo[locale]["sha256"], "Existing DiP logo body changed")
        maker_checks.append({"locale": locale, "manufacturer_id": mid, "status": "PASS",
                             "public_projection": current, "authoritative_item_count": detail["item_count"]})
    generic, recs = paged("/manufacturers")
    result["request_receipts"].extend(recs)
    require({r["id"] for r in generic} == {r["id"] for r in baseline["generic_manufacturer_listing"]},
            "Generic maker UUID set changed")
    known = {r["id"] for r in baseline["manufacturers"]}
    require({r["manufacturer"]["id"] for r in live["en"].values()} | {r["id"] for r in generic} | known == known,
            "A new public maker identity appeared")
    for path, key in (("/brands", "brands"), ("/scales", "scales")):
        rows, recs = paged(path)
        result["request_receipts"].extend(recs)
        require(sorted(rows, key=lambda r: r["id"]) == sorted(baseline[key], key=lambda r: r["id"]),
                "Canonical " + key + " lookup changed")
    for name, sha in [("production-mutation-ledger.json", ledger_sha),
                      ("production-mutation-ledger-at-final-verification.json", ledger_snapshot_sha),
                      ("preflight-public-catalogue.json", baseline_sha),
                      ("preflight-dip-logo-public-bodies.json", logo_before_sha),
                      ("publication-scope-amendment.json", amendment_sha),
                      ("three-ZIM-preorder-current-decision.json", counterproof_sha),
                      ("root-narrow-identity-adoption.json", narrow_adoption_sha),
                      ("narrow-three-identity-decisions.json", narrow_decision_sha),
                      *[(name, sha) for name, (_, sha) in owner_receipts.items()]]:
        require(digest((WORK / name).read_bytes()) == sha, "Frozen input changed during verification")
    require({p.name for p in WORK.glob("publication-plan-batch-*.json")} == set(documents),
            "Publication batch file set changed during verification")
    for name, (_, sha) in documents.items():
        require(digest((WORK / name).read_bytes()) == sha, "Immutable publication batch changed")
    if media_sha:
        require(digest((WORK / media_ref["path"]).read_bytes()) == media_sha, "Approved media plan changed")
    result.update(status="PASS_PUBLIC_SCOPE", completed_at_utc=now(), verified_published_items=count,
        new_illustrated_items=len(media), new_unillustrated_items=count-len(media), generation_calls=0,
        global_public_census={"status": "PASS", "total": baseline["total"]+count,
            "old_ids_preserved": baseline["total"], "old_item_projection_changed_fields": [],
            "primary_media_reference_count": 1307+len(media), "both_locales_compared": list(LOCALES),
            "new_ids": sorted(ids), "old_missing_primary_ids_preserved": baseline["missing_primary_item_ids"],
            "compared_old_fields": list(baseline["items"][0]),
            "items": sorted(projections["en"].values(), key=lambda r: r["id"]),
            "items_ru": sorted(projections["ru"].values(), key=lambda r: r["id"])},
        known_manufacturer_checks={"count": len(known), "added_public_ids": [], "rows": maker_checks,
                                  "private_all_state_inventory_audited": False},
        existing_DiP_logo={"status": "PASS_UNCHANGED_BYTES", "locales": logo_bodies},
        brand_and_scale_lookups_unchanged=True,
        item_descriptions={"status": "NOT_EXPOSED_PUBLIC_API_ACTUAL_OWNER_WITNESSES_BOUND",
                           "actual_owner_ui_witness_covered": count})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="NEW receipt path inside this work directory")
    args = parser.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = (args.output or WORK / ("final-public-verification-" + stamp + ".json")).resolve()
    if not output.is_relative_to(WORK) or output.exists():
        parser.error("Output must be a NEW path inside DiP work directory")
    try:
        result = verify()
    except VerificationFailure as error:
        result = {"schema": "DIP_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1", "status": "FAILED",
                  "at_utc": now(), "error": str(error), "production_mutations": False, "signed_urls_persisted": False}
    except Exception as error:
        result = {"schema": "DIP_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1", "status": "FAILED",
                  "at_utc": now(), "error_type": type(error).__name__, "error": "Unexpected error; URL and response omitted",
                  "production_mutations": False, "signed_urls_persisted": False}
    with output.open("x") as stream:
        stream.write(json.dumps(result, ensure_ascii=False, indent=2)+"\n")
    print(json.dumps({"status": result["status"], "receipt": str(output),
                     "receipt_sha256": digest(output.read_bytes()),
                     "verified_published_items": result.get("verified_published_items"), "error": result.get("error")}))
    return 1 if result["status"] == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
