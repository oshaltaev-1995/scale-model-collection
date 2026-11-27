#!/usr/bin/env python3
"""SSM anonymous final verifier for the bound524-card/3-binding/2-master scope.

Exact final ledger and complete524 Owner readback are bound for root NET capture.
Only HTTPS GET; no auth/cookies/private DB/browser/uploads/generation/mutations.
Signed grants remain in memory. Only a NEW local verification receipt is written.
Public DTOs omit canonical authoring names/descriptions and original media SHA;
actual full Owner field-hash witnesses are independently recomputed from plans.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
import zipfile
from PIL import Image

WORK = Path(__file__).resolve().parent
REPO = WORK.parent.parent
API = "https://omaverstas.com/api/v1/catalogue"
SSM = "0268042b-96f1-4b37-9dae-681535d84003"
ARCHIVE_SHA256 = "7d4dab91fd1258403a577688ddfd5f72636a7afcd714a089a969196a82db5dac"
NAMES_ARCHIVE_SHA256 = "70b438661a323fbebcd29a16e620008da552752102b364522ebba120b4cd5af2"
BASELINE_SHA256 = "2f085aa9f095225edd4de10cd1e0c4bde6e2de88a38ac1501491b9239eb85682"
FINAL_INPUTS_BOUND = True
LEDGER_SHA256 = "d600d845b02faa4b9b3b3ec54269d4979b668cc020960cc463f9e36e9c89e02b"
FINAL_OWNER_FILENAME = "owner-final524-readback.json"
FINAL_OWNER_SHA256 = "c75c4498bbf971066e23cf07a807afc563839141267d62fae83502b1c077cc17"
FINAL_MEDIA_PLAN_SHA256 = "054c8eb8828285a0148a75749a3c5d808f8b32e8aa946a9f2d2ad530287a50d4"
NAME_AMENDMENT_SHA256 = "05bb899c89a5616fed64d116fc96aec28b61c214904de2ba16016ae9e2c98e28"
SCOPE_ADOPTION_SHA256 = "3c7afc3238f18c168ec259ee271bdf7df864760fe0f9875ac6a4d4e66475e97a"
MEDIA_ADOPTION_SHA256 = "54cbb00f5e52482fcc47e485a394d0a84fa44ebe9d176f3ca094e1760b392404"
LOGO_NATIVE_SHA256 = "d413541f1dfde0f926a86f4f397ffd27e6f707fe5c3e9ac57cc0d9c682864e6d"
LOGO_BODY_SHA256 = "466584db717aeea12061ea1cebc51522408a4c8f059da4deaa353059f48b50ae"
LOGO_EXPECTED_PROOF_SHA256 = "dfe0413f977c7444ea6057941834fb34388461fa1f12ea802102963397f655cd"
LOGO_ACTUAL_PROOF_SHA256 = "984299a2093db0d7a2ff6264d3e9cc9f51fca0b8c52e3615d66117b18c61fae0"
PROCESSOR_SHA256 = "ad8d0151505cec8e5023dcee28c3ec1c77e544ea958d0413e998ffc86772cb44"
MAX_RESPONSE_BYTES = 20 * 1024**2
LOCALES = ("ru", "en")
OWNER_FIELDS = ("manufacturer_id", "name", "display_name_ru", "display_name_en", "description_ru", "description_en", "brand_id", "scale_id", "series_id", "article_number", "issue_number", "prototype_model", "colour_name", "prototype_production_years", "prototype_production_years_source", "release_date", "aliases", "display_order", "editorial_state")
SEALED_BATCHES = {
    "publication-plan-batch-01.json": {
        "sha256": "30ef891cb75df2739439d39c72420b9813e3a27cde771f3ffe9fe78fa301fb7f",
        "count": 9
    },
    "publication-plan-batch-02.json": {
        "sha256": "3444d0d51990cde5a7d5d4822cb1a1f010ae47b97d784dc2609637e26a64f559",
        "count": 19
    },
    "publication-plan-batch-03.json": {
        "sha256": "a53abebc3b470ddd2f967f8866e44dc42ef459344964f1c295dc3fbb87ff60d0",
        "count": 30
    },
    "publication-plan-batch-04.json": {
        "sha256": "c2e1461f4fcb98f272944b06b1377dab216afc520551444f1c53af726aec68ce",
        "count": 40
    },
    "publication-plan-batch-05.json": {
        "sha256": "93d3efd13ad1440fb757a2df8c9ec3e8fda9fe979ec990e11ce1b759f2378fa8",
        "count": 30
    },
    "publication-plan-batch-06.json": {
        "sha256": "875ac0c2373ed03acca06a2fbc455fb87d98deb5f8137f5e892cb4c1a70bf888",
        "count": 31
    },
    "publication-plan-batch-07.json": {
        "sha256": "67950bdb09eb3b39963477bee7fd7ca3463c414ed7d8aa66e898014fe10fc06f",
        "count": 30
    },
    "publication-plan-batch-08.json": {
        "sha256": "5549d244a4be63665a1f7e2f8af463f1280d084b5a032604341a301b8b244855",
        "count": 30
    },
    "publication-plan-batch-09.json": {
        "sha256": "67987e49854670f6295cfe108dc0d538fca7bad488c8b9b5a6c42a6d30f6dea3",
        "count": 30
    },
    "publication-plan-batch-10.json": {
        "sha256": "232843fa1a7d2bb71bb4fec2d56a132d5844a29a4404db229cda29a256e294fb",
        "count": 30
    },
    "publication-plan-batch-11.json": {
        "sha256": "2cec278fcf06f476024408b9f1207a02d0bb6da4080e2502d9e6eb0406e960f9",
        "count": 30
    },
    "publication-plan-batch-12.json": {
        "sha256": "9a1ced3c9af71d60b65af4f03be0639860414c1733d2101403157094ba9399b6",
        "count": 30
    },
    "publication-plan-batch-13.json": {
        "sha256": "fca451cb55316bf7e849eab2eb8356b06c95f5eaa2e948ddc82d7abe460abca5",
        "count": 30
    },
    "publication-plan-batch-14.json": {
        "sha256": "c0affed29783f0f629dd18022ca75c0df4d2931d22332d1f625a4d78211d289f",
        "count": 36
    },
    "publication-plan-batch-80.json": {
        "sha256": "b3ccbfb0b012ea29a5bf20b3b0907b435f70676cd5ebf33230b265a1ca781440",
        "count": 20
    },
    "publication-plan-batch-81.json": {
        "sha256": "8bbf7cbfb2b6d3f7b8342d40470711e83b118377052b0d31ada64384747d0310",
        "count": 20
    },
    "publication-plan-batch-82.json": {
        "sha256": "9818993a46e6a73c5f50548917ba5705da02fee4acf4ab11f084be075aceda79",
        "count": 20
    },
    "publication-plan-batch-90.json": {
        "sha256": "23a8d149c3e85295af54a5607ec3e59ef63bddd351dcc2fa139278c9366f9c6c",
        "count": 20
    },
    "publication-plan-batch-91.json": {
        "sha256": "38288e1046f01f476351063a1c9485b7245fc2c83652caad41404ddb3509cf0b",
        "count": 20
    },
    "publication-plan-batch-92.json": {
        "sha256": "b4151308ad387cccc8981d6e01c6888974cf2c6c5c1c67ac78eea3acdc37903a",
        "count": 19
    }
}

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
        "User-Agent": "OMA-Authorized-Anonymous-SSM-Final-Readback/1.0",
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
    """Exact stable projection used by the frozen SSM baseline; excludes grants."""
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
    require(FINAL_INPUTS_BOUND is True and isinstance(LEDGER_SHA256, str)
            and re.fullmatch(r"[0-9a-f]{64}", LEDGER_SHA256) is not None
            and isinstance(FINAL_OWNER_SHA256, str)
            and re.fullmatch(r"[0-9a-f]{64}", FINAL_OWNER_SHA256) is not None,
            "Final complete SSM ledger and524 Owner evidence are not yet bound; network refused")


def approved_fields(documents, amendment, adoption):
    """Actual20 source files; apply only the exact five authorized name corrections."""
    require(set(documents) == set(SEALED_BATCHES), "Exact20 original sealed plans required")
    amend, amend_sha = amendment
    scope, scope_sha = adoption
    require(amend_sha == NAME_AMENDMENT_SHA256
            and amend["status"] == "ROOT_ADOPTED_BEFORE_ANY_TARGETED_PUBLICATION"
            and amend["change_count"] == len(amend["changes"]) == 5
            and amend["only_field_changed"] == "catalogue_fields.name"
            and amend["all_other_fields_unchanged"] is True
            and amend["no_added_removed_candidates"] is True,
            "Exact root five-name amendment required")
    require(scope_sha == SCOPE_ADOPTION_SHA256 and scope["manufacturer_id"] == SSM
            and scope["approved_item_count"] == 524
            and scope["source_archive_sha256"] == ARCHIVE_SHA256
            and scope["baseline_sha256"] == BASELINE_SHA256
            and scope["held_road_candidates"] == ["SSM1024"]
            and scope["canonical_name_amendment"]["sha256"] == amend_sha,
            "Bound root524 scope differs")
    require({r["filename"]: {k:r[k] for k in ("sha256", "count")}
             for r in scope["publication_batches"]} == SEALED_BATCHES
            and len(scope["publication_batches"]) == 20, "Root adoption source inventory differs")
    expected, batches = {}, {}
    for name, (doc, sha) in documents.items():
        require(sha == SEALED_BATCHES[name]["sha256"]
                and doc["count"] == SEALED_BATCHES[name]["count"] == len(doc["items"])
                and doc["status"].startswith("SEALED_") and bool(doc["sealed_at_utc"]),
                "Immutable original batch SHA/count/seal differs")
        require(doc["manufacturer_id"] == SSM and doc["source_archive_sha256"] == ARCHIVE_SHA256
                and doc["frozen_public_baseline_sha256"] == BASELINE_SHA256
                and doc["generation_calls"] == 0, "Batch identity or generation differs")
        for source in doc["items"]:
            row = deepcopy(source)
            candidate = row["candidate_id"]
            require(candidate not in expected and candidate != "SSM1024"
                    and row["proposed_action"] == "CREATE" and row["existing_uuid"] is None
                    and row["comparison_code_key_not_factory_article"] == candidate,
                    "Duplicate, held, unknown-action or existing candidate")
            fields = row["catalogue_fields"]
            require(fields["manufacturer_id"] == SSM and row["new_generation_allowed"] is False
                    and row["media"]["generation_allowed"] is False,
                    "Unexpected maker or generation allowance")
            require(all(fields[k] is None for k in ("series_id", "issue_number", "release_date",
                    "prototype_production_years", "prototype_production_years_source"))
                    and fields["aliases"] == [], "Unapproved series/issue/date/year/alias")
            expected[candidate] = row
            batches[candidate] = int(name[-7:-5])
    require(len(expected) == 524, "Exact524 candidate scope differs")
    require({c["candidate_id"] for c in amend["changes"]}
            == {"SSM7029", "SSM1483", "SSM1484", "SSM1488", "SSM2001"},
            "Unknown or repeated amended candidate")
    require(len({c["candidate_id"] for c in amend["changes"]}) == 5,
            "Duplicate amended candidate")
    for name, sha in amend["original_sealed_plan_sha256"].items():
        require(name in documents and documents[name][1] == sha, "Amendment original plan changed")
    for change in amend["changes"]:
        candidate = change["candidate_id"]
        fields = expected[candidate]["catalogue_fields"]
        require(change["field"] == "name" and change["batch"] == batches[candidate]
                and fields["name"] == change["old_value"]
                and change["new_value"] == candidate + " — " + fields["display_name_en"],
                "Unknown field, batch, prior name or derivation in amendment")
        fields["name"] = change["new_value"]
    return expected, batches


def catalogue_scope(ledger, documents, amendment, adoption):
    require(ledger.get("publication_scope_sealed") is True
            and ledger.get("state") in ("ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION",
                                       "COMPLETE_PRODUCTION_PUBLIC_SCOPE_VERIFIED"),
            "Root must finish and seal the actual complete publication scope")
    require(ledger["baseline_sha256"] == BASELINE_SHA256
            and ledger["manufacturer"]["id"] == SSM, "Wrong baseline or new SSM identity")
    expected, batches = approved_fields(documents, amendment, adoption)
    refs = ledger["publication_batches"]
    require(len(refs) == 20 and {r["filename"]:{k:r[k] for k in ("sha256", "count")}
            for r in refs} == SEALED_BATCHES, "Actual final source batch inventory differs")
    require(ledger["canonical_name_amendment"] == {"path":"root-canonical-name-amendment.json",
            "sha256":NAME_AMENDMENT_SHA256,"name_only_changes":5}
            and ledger["planning_scope_adoption"] == {"path":"publication-scope-adoption.json",
            "sha256":SCOPE_ADOPTION_SHA256}, "Root scope/amendment reference differs")
    actual = ledger["new_items"]
    require(ledger["approved_item_count"] == 524 and isinstance(actual,list) and len(actual) == 524,
            "Root actual publication ledger is partial or extra")
    mapping = {}
    for row in actual:
        candidate = row["candidate_id"]
        require(candidate in expected and candidate not in mapping and row["state"] == "published"
                and row["batch"] == batches[candidate]
                and row["comparison_code_key"] == candidate,
                "Unexpected, duplicate or unpublished target")
        require(isinstance(row["id"],str) and re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}",row["id"]),
                "Actual target UUID missing")
        mapping[candidate] = row["id"]
    require(len(set(mapping.values())) == len(mapping), "Actual target UUID repeats")
    require(ledger["generation_calls"] == 0 and ledger["code_deployment"] is False
            and ledger["direct_database_mutation"] is False, "Unexpected generation/code/database mutation")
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
    approved = {row["article_as_source"]: row for row in rows}
    media = {article: row for article, row in actual_by_article.items()}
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
        require(actual["article"] == approved_row["article_as_source"] == candidate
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
    require(row["id"] == item_id and row["manufacturer"]["id"] == SSM, "New item identity differs")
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
        "manufacturer_id": SSM, "q": query, "page": 1, "page_size": 100})
    rows = [row for row in page["items"] if row["id"] == item_id]
    require(len(rows) == 1, "Fresh scoped gallery query did not uniquely return target UUID")
    gallery = rows[0]
    check_item(gallery, expected, candidate, item_id, media, "en")
    image = gallery["primary_image"]
    require((image["width"], image["height"]) == (960, 640), "Native3to2gallery metadata differs")
    gallery_body = inspect_image(image["url"], label="Fresh SSM gallery", expected_dimensions=(960, 640))
    detail, detail_rec = get_json("/items/" + item_id, locale="en")
    check_item(detail, expected, candidate, item_id, media, "en")
    image = detail["primary_image"]
    require((image["width"], image["height"]) == (1536, 1024), "Native3to2detail metadata differs")
    detail_body = inspect_image(image["url"], label="Fresh SSM detail", expected_dimensions=(1536, 1024))
    return candidate, {"gallery": gallery_body, "detail": detail_body}, [gallery_rec, detail_rec]


def old_preservation(baseline, projections, ids, locale):
    old = {row["id"]: row for row in baseline["items_ru" if locale == "ru" else "items"]}
    require(set(projections) - set(old) == ids and not set(old) - set(projections),
            "Unexpected global added or removed UUIDs in " + locale)
    require(all(projections[item_id] == row for item_id, row in old.items()),
            "Old public fields/timestamps/media bindings changed in " + locale)
    return old


def source_preservation():
    """Recompute both ZIPs and all18+4 declared members, also extracted originals."""
    audit, audit_sha = read_json('source-intake-checksum-audit.json')
    require(audit_sha == 'edc76c255e3b3b95159628476baded01a26b84796d32185716b99e5d111fa549',
            'Source checksum intake changed')
    receipts = []
    for name, intake_sha, archive_sha, count, index in (
        ('research-archive-intake.json','efac361425e60ce477c3c53e56a34522d528bcbb088fa9b33e01fc499606d691',ARCHIVE_SHA256,18,0),
        ('names-archive-intake.json','5bc714f977a887eed54fbada0fd54d5faaf69e4b43570e8ada8923b49b0a236f',NAMES_ARCHIVE_SHA256,4,1)):
        intake, sha = read_json(name)
        require(sha == intake_sha and intake['sha256'] == archive_sha,
                'Original source intake identity differs')
        raw = Path(intake['source_archive']).read_bytes()
        require(digest(raw) == archive_sha and len(raw) == intake['bytes'], 'Original source archive changed')
        entries = audit['checks'][index]['checksums']
        directory = Path(audit['checks'][index]['directory'])
        require(len(entries) == audit['checks'][index]['count'] == count,
                'All18+4 original declared checksums required')
        with zipfile.ZipFile(BytesIO(raw)) as archive:
            names = archive.namelist()
            manifests = [n for n in names if n.endswith('SHA256SUMS.txt')]
            require(len(manifests) == 1, 'Exactly one original checksum manifest required')
            manifest = manifests[0]
            prefix = manifest[:-len('SHA256SUMS.txt')]
            declared = {}
            for line in archive.read(manifest).decode('utf-8-sig').splitlines():
                if not line.strip(): continue
                item_sha, filename = line.split(maxsplit=1)
                filename = filename.lstrip('*').strip()
                relative = PurePosixPath(filename)
                require(not relative.is_absolute() and '..' not in relative.parts
                        and filename not in declared and re.fullmatch(r'[0-9a-f]{64}',item_sha),
                        'Unsafe or duplicate declared archive member')
                member = prefix + filename
                require(member in names and digest(archive.read(member)) == item_sha,
                        'Original ZIP declared member SHA differs')
                require(digest((directory/filename).read_bytes()) == item_sha,
                        'Extracted original source member changed')
                declared[filename] = item_sha
            require(len(declared) == count and declared == {r['file']:r['sha256'] for r in entries},
                    'Original checksum manifest inventory changed')
        receipts.append({'archive_sha256':archive_sha,'declared_checksums_recomputed':count,
                         'original_archive_and_extracted_members_unchanged':True})
    return {'status':'PASS','archives':receipts,'source_declared_checksums':18,'names_declared_checksums':4,
            'archive_builder_code_executed':False,'untrusted_archive_scripts_executed':False}


def owner_field_witnesses(ledger, mapping, receipts, expected):
    require(ledger['owner_field_readbacks'] == [{'path':FINAL_OWNER_FILENAME,'sha256':FINAL_OWNER_SHA256}]
            and set(receipts) == {FINAL_OWNER_FILENAME}, 'Exact complete final524 Owner reference required')
    doc, sha = receipts[FINAL_OWNER_FILENAME]
    require(sha == FINAL_OWNER_SHA256 and doc['actual_browser_authenticated_GET'] is True
            and doc['mismatches'] == [] and doc['exact_fields_checked'] == 524
            and set(doc['checked_fields']) == set(OWNER_FIELDS) and len(doc['checked_fields']) == 19,
            'Actual Owner19-field witness failed or incomplete')
    ids = doc['UUIDs']
    require(isinstance(ids,list) and len(ids) == len(set(ids)) == 524
            and set(ids) == set(mapping.values()), 'Owner UUID coverage differs')
    if 'source_plan_sha256' in doc:
        require(doc['source_plan_sha256'] == {n:r['sha256'] for n,r in SEALED_BATCHES.items()},
                'Owner source plan inventory differs')
    if 'canonical_name_amendment_sha256' in doc:
        require(doc['canonical_name_amendment_sha256'] == NAME_AMENDMENT_SHA256,
                'Owner canonical name amendment differs')
    inverse = {item_id:candidate for candidate,item_id in mapping.items()}
    vectors = []
    for item_id in sorted(ids):
        values = {**expected[inverse[item_id]]['catalogue_fields'],
                  'display_order':0,'editorial_state':'published'}
        vectors.append([item_id,*[values[k] for k in doc['checked_fields']]])
    exact_hash = digest(json.dumps(vectors,ensure_ascii=False,separators=(',',':')).encode('utf-8'))
    require(exact_hash == doc['actual_owner_projection_sha256']
            == doc['expected_exact_sealed_plan_projection_sha256'],
            'Actual Owner hash differs from independently recomputed effective sealed fields/UUIDs')
    return {'status':'PASS_BOUND_ACTUAL_OWNER_19_FIELD_READBACK','unique_target_ids':524,
            'receipt':FINAL_OWNER_FILENAME,'receipt_sha256':sha,'checked_fields':doc['checked_fields'],
            'owner_projection_sha256_independently_recomputed':exact_hash,
            'independently_exposed_anonymously':False}


def logo_scope(ledger):
    expected, sha = read_json('logo-independent-expected-body.json')
    actual, actual_sha = read_json('logo-actual-public-ru-en.json')
    require(sha == LOGO_EXPECTED_PROOF_SHA256 and actual_sha == LOGO_ACTUAL_PROOF_SHA256
            and expected['source_sha256'] == LOGO_NATIVE_SHA256
            and expected['processor_sha256'] == PROCESSOR_SHA256
            and expected['expected_logo_dimensions'] == [960,614]
            and expected['expected_logo_byte_size'] == 56156
            and expected['expected_logo_sha256'] == LOGO_BODY_SHA256,
            'Exact source/code-derived logo proof differs')
    require(digest((REPO/expected['processor_file']).read_bytes()) == PROCESSOR_SHA256,
            'Independently reviewed logo processor changed')
    logo = ledger['logo']
    require(logo['action'] == 'UPLOAD_OWN_SHARED_RU_EN' and logo['state'] == 'succeeded'
            and logo['source_sha256'] == logo['actual_owner_original_sha256'] == LOGO_NATIVE_SHA256
            and logo['actual_owner_original_sha_witness'] is True
            and logo['actual_ui_activation_verified'] is True and logo['uploads'] == 1
            and logo['generation_calls_this_task'] == 0,
            'Actual own-logo upload/activation/original-SHA witness differs')
    raw = Path(logo['source_path']).read_bytes()
    require(digest(raw) == LOGO_NATIVE_SHA256,'Own source logo bytes changed')
    with Image.open(BytesIO(raw)) as image:
        image.load()
        require(image.format == 'PNG' and image.size == (1536,1024) and image.mode == 'RGBA',
                'Own source logo format changed')
    return {'status':'PASS_BOUND_NATIVE_AND_INDEPENDENT_PROCESSOR_REPRODUCTION',
            'native_sha256':LOGO_NATIVE_SHA256,'expected_body_sha256':LOGO_BODY_SHA256,
            'expected_dimensions':[960,614],'expected_bytes':56156,
            'expected_proof_sha256':sha,'previous_actual_body_receipt_sha256':actual_sha,
            'processor_sha256':PROCESSOR_SHA256}


def manufacturer_creation(ledger):
    maker = ledger['manufacturer']
    require(maker['id'] == SSM and maker['created_this_task'] is True
            and maker['state'] == 'published' and maker['actual_owner_ui_saved_published'] is True
            and maker['canonical_name'] == 'Start Scale Models (SSM)'
            and maker['display_name_ru'] == maker['display_name_en'] == 'Start Scale Models (SSM)'
            and maker['is_catalogue_placeholder'] is False and maker['display_order'] == 0
            and maker['official_website_url'] == 'https://startscalemodels.eu/',
            'Actual new SSM maker Owner witness differs')
    return maker


def authoritative_maker_count(detail, count):
    # Nested manufacturer.item_count is a DTO default0, not the authoritative count.
    require(detail['item_count'] == count and detail['series'] == [],
            'New maker authoritative item count or actual series differs')


def local_inputs():
    """All complete local proofs must pass before the first anonymous request."""
    guard_final_inputs()
    ledger, ledger_sha = read_json('production-mutation-ledger.json')
    require(ledger_sha == LEDGER_SHA256, 'Exact final root ledger changed')
    _, snapshot_sha = read_json('production-mutation-ledger-at-final-verification.json')
    require(snapshot_sha == ledger_sha, 'Immutable at-final ledger differs')
    baseline, baseline_sha = read_json('preflight-public-catalogue.json')
    require(baseline_sha == BASELINE_SHA256 and baseline['total'] == 1689
            and baseline['primary_media_reference_count'] == 1324
            and len(baseline['manufacturers']) == 14 and len(baseline['brands']) == 50
            and len(baseline['scales']) == 1 and baseline['target_SSM_public_items'] == 0,
            'Expected exact1689/1324/14 baseline with50brands/1scale')
    documents = {name:read_json(name) for name in SEALED_BATCHES}
    require({p.name for p in WORK.glob('publication-plan-batch-*.json')} == set(documents),
            'Undeclared extra publication plan')
    amendment = read_json('root-canonical-name-amendment.json')
    adoption = read_json('publication-scope-adoption.json')
    expected,mapping = catalogue_scope(ledger,documents,amendment,adoption)
    require(not set(mapping.values()).intersection(row['id'] for row in baseline['items']),
            'New UUID overlaps baseline')
    brands = {r['id'] for r in baseline['brands']}
    scales = {r['id'] for r in baseline['scales']}
    require(all((r['catalogue_fields']['brand_id'] is None or r['catalogue_fields']['brand_id'] in brands)
            and r['catalogue_fields']['scale_id'] in scales for r in expected.values()),
            'Unapproved new brand/scale lookup identity')
    ref = ledger['approved_media_plan']
    require(ref == {'path':'media-upload-plan.json','sha256':FINAL_MEDIA_PLAN_SHA256,
                    'target_count':3,'unique_original_sha_count':2}, 'Exact final3target/2native media scope differs')
    media_plan, media_sha = read_json(ref['path'])
    require(media_sha == FINAL_MEDIA_PLAN_SHA256, 'Exact media plan changed')
    media_adoption, media_adoption_sha = read_json('root-media-scope-final.json')
    require(media_adoption_sha == MEDIA_ADOPTION_SHA256
            and media_plan['root_adoption_sha256'] == media_adoption_sha
            and {r['article_as_source'] for r in media_plan['rows']} == set(media_adoption['adopted_articles'])
            == {'SSM1026','SSM1054','SSM1174'}, 'Exact root media adoption differs')
    media,native_proofs = media_scope(ledger,expected,mapping,media_plan)
    owner_receipts = {ref['path']:read_json(ref['path']) for ref in ledger['owner_field_readbacks']}
    owner_proof = owner_field_witnesses(ledger,mapping,owner_receipts,expected)
    source_proof = source_preservation()
    logo_proof = logo_scope(ledger)
    manufacturer_creation(ledger)
    hashes = {'production-mutation-ledger.json':ledger_sha,
              'production-mutation-ledger-at-final-verification.json':snapshot_sha,
              'preflight-public-catalogue.json':baseline_sha,
              'root-canonical-name-amendment.json':amendment[1],
              'publication-scope-adoption.json':adoption[1],
              'media-upload-plan.json':media_sha,'root-media-scope-final.json':media_adoption_sha,
              'logo-independent-expected-body.json':LOGO_EXPECTED_PROOF_SHA256,
              'logo-actual-public-ru-en.json':LOGO_ACTUAL_PROOF_SHA256,
              FINAL_OWNER_FILENAME:FINAL_OWNER_SHA256,
              **{name:sha for name,(_,sha) in documents.items()}}
    return ledger,baseline,expected,mapping,media,native_proofs,owner_proof,source_proof,logo_proof,hashes


def verify():
    ledger,baseline,expected,mapping,media,native_proofs,owner_proof,source_proof,logo_proof,hashes = local_inputs()
    count,ids = len(expected),set(mapping.values())
    result = {'schema':'SSM_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1','started_at_utc':now(),
        'production_mutations':False,'cookies_or_authorization_used':False,'private_database_access':False,
        'signed_urls_persisted':False,'public_image_downloads_saved_to_disk':False,
        'input_sha256':hashes,'source_preservation':source_proof,'native_master_checks':native_proofs,
        'actual_owner_authoring_field_readbacks':owner_proof,'logo_independent_expected_body':logo_proof,
        'request_receipts':[],'items':[], 'coverage_limits':[
            'Paginated HTTPS capture is not an atomic private database snapshot; first pages are checked again.',
            'Item descriptions/canonical authoring names and original media SHA are not exposed anonymously; actual Owner19-field and original-SHA witnesses remain required.',
            'Original donor SHA lineage uses retained historical Owner records or guarded successful publication events; current anonymous donor UUID binding does not expose original SHA.',
            'Old preservation compares exact frozen RU/EN public fields, timestamps and primary media references.',
            'All14 known existing maker fields/logo presence are compared; the new SSM logo has an independent source/code-derived expected body hash.',
            'Generic listing plus published item maker IDs and frozen known IDs do not enumerate unknown empty grouped/private makers.',
            'Gallery/detail WebP hashes are not compared with original PNG hashes. Authenticated thumbnail bodies are outside this anonymous scope.']}
    live,projections = {},{}
    for locale in LOCALES:
        rows,recs = paged('/items',locale=locale)
        result['request_receipts'].extend(recs)
        live[locale] = {r['id']:r for r in rows}
        projections[locale] = {r['id']:item_projection(r) for r in rows}
        require(len(rows) == baseline['total']+count, 'Final global count differs in '+locale)
        old_preservation(baseline,projections[locale],ids,locale)
        require({r['id'] for r in rows if r['manufacturer']['id'] == SSM} == ids,
                'Actual SSM published UUID set differs')
        missing = set(baseline['missing_primary_item_ids']) | {mapping[c] for c in expected if c not in media}
        require({r['id'] for r in rows if r['primary_image'] is None} == missing,
                'Exact final missing-image set differs')
        require(sum(r['primary_image'] is not None for r in rows) == 1324+len(media),
                'Final primary reference count differs')
    records = {}
    for candidate,row in expected.items():
        records[candidate] = {'candidate_id':candidate,'item_id':mapping[candidate],'locales':{
            loc:check_item(live[loc][mapping[candidate]],row,candidate,mapping[candidate],media,loc) for loc in LOCALES}}
        result['items'].append(records[candidate])
    with ThreadPoolExecutor(max_workers=4) as pool:
        def read_detail(pair):
            candidate,locale = pair
            detail,rec = get_json('/items/'+mapping[candidate],locale=locale)
            check_item(detail,expected[candidate],candidate,mapping[candidate],media,locale)
            image = detail['primary_image']
            if image: require((image['width'],image['height']) == (1536,1024),'Detail native3to2 metadata differs')
            current = item_projection(detail)
            gallery = projections[locale][mapping[candidate]]
            require({k:v for k,v in current.items() if k!='primary_image'}
                    == {k:v for k,v in gallery.items() if k!='primary_image'},
                    'New detail/list stable fields differ')
            return rec
        for rec in pool.map(read_detail,[(c,loc) for c in expected for loc in LOCALES]):
            result['request_receipts'].append(rec)
    with ThreadPoolExecutor(max_workers=4) as pool:
        def read_media(candidate):
            return fresh_target_media(candidate,expected[candidate],mapping[candidate],media)
        for candidate,derivatives,recs in pool.map(read_media,media):
            records[candidate]['actual_public_derivatives'] = derivatives
            records[candidate]['owner_recorded_original_sha256'] = media[candidate]['original_sha256']
            records[candidate]['original_sha_independently_exposed_anonymously'] = False
            records[candidate]['grants_refreshed_and_consumed_immediately'] = True
            result['request_receipts'].extend(recs)
    old_makers = {(r['locale'],r['manufacturer']['id']):r for r in baseline['manufacturer_details_ru_en']}
    known = {r['id'] for r in baseline['manufacturers']}
    require({mid for _,mid in old_makers} == known and len(old_makers) == 28 and SSM not in known,
            'Exact14 old manufacturer inventory differs')
    maker_checks,logo_bodies = [],{}
    for (locale,mid),old in old_makers.items():
        detail,rec = get_json('/manufacturers/'+mid,locale=locale)
        result['request_receipts'].append(rec)
        current = maker_projection(detail['manufacturer'])
        require(current == old['manufacturer'] and detail['item_count'] == old['item_count'],
                'Pre-existing maker public fields/count changed')
        maker_checks.append({'locale':locale,'manufacturer_id':mid,'status':'PASS',
                             'public_projection':current,'authoritative_item_count':detail['item_count']})
    maker = manufacturer_creation(ledger)
    for locale in LOCALES:
        detail,rec = get_json('/manufacturers/'+SSM,locale=locale)
        result['request_receipts'].append(rec)
        current = maker_projection(detail['manufacturer'])
        require(current['id'] == SSM and current['name'] == current['display_name'] == maker['display_name_'+locale]
                and current['description'] == maker['description_'+locale]
                and current['is_catalogue_placeholder'] is False and current['public_logo_present'] is True,
                'New localized SSM manufacturer fields differ')
        authoritative_maker_count(detail,count)
        logo_bodies[locale] = inspect_image(detail['manufacturer']['logo_url'],label='New own SSM logo '+locale,
            expected_dimensions=(960,614),require_transparency=True)
        require(logo_bodies[locale]['sha256'] == LOGO_BODY_SHA256 and logo_bodies[locale]['bytes'] == 56156,
                'New logo bytes differ from independent source/code reproduction')
        maker_checks.append({'locale':locale,'manufacturer_id':SSM,'status':'PASS',
                             'public_projection':current,'authoritative_item_count':detail['item_count']})
    generic,recs = paged('/manufacturers')
    result['request_receipts'].extend(recs)
    require({r['id'] for r in generic} == {r['id'] for r in baseline['generic_manufacturer_listing']} | {SSM},
            'Generic maker UUID set differs from old plus exactly new SSM')
    require({r['manufacturer']['id'] for r in live['en'].values()} | {r['id'] for r in generic} | known == known | {SSM},
            'Unexpected public maker identity appeared')
    for path,key in (('/brands','brands'),('/scales','scales')):
        rows,recs = paged(path)
        result['request_receipts'].extend(recs)
        require(sorted(rows,key=lambda r:r['id']) == sorted(baseline[key],key=lambda r:r['id']),
                'Canonical '+key+' lookup changed')
    for name,sha in hashes.items():
        require(digest((WORK/name).read_bytes()) == sha,'Frozen input changed during verification')
    require({p.name for p in WORK.glob('publication-plan-batch-*.json')} == set(SEALED_BATCHES),
            'Original publication file set changed during verification')
    # Both originals and extracted inputs are checked again after the live read.
    require(source_preservation() == source_proof,'Original source archives changed during verification')
    result.update(status='PASS_PUBLIC_SCOPE',completed_at_utc=now(),verified_published_items=count,
        new_illustrated_items=len(media),new_unillustrated_items=count-len(media),generation_calls=0,
        global_public_census={'status':'PASS','total':baseline['total']+count,
            'old_ids_preserved':baseline['total'],'old_item_projection_changed_fields':[],
            'primary_media_reference_count':1324+len(media),'both_locales_compared':list(LOCALES),
            'new_ids':sorted(ids),'old_missing_primary_ids_preserved':baseline['missing_primary_item_ids'],
            'compared_old_fields':list(baseline['items'][0]),
            'items':sorted(projections['en'].values(),key=lambda r:r['id']),
            'items_ru':sorted(projections['ru'].values(),key=lambda r:r['id'])},
        known_manufacturer_checks={'count':15,'added_public_ids':[SSM],'rows':maker_checks,
                                  'private_all_state_inventory_audited':False},
        new_SSM_logo={'status':'PASS_EXACT_INDEPENDENT_EXPECTED_BYTES','locales':logo_bodies},
        brand_and_scale_lookups_unchanged=True,
        item_descriptions={'status':'NOT_EXPOSED_PUBLIC_API_ACTUAL_OWNER_WITNESS_BOUND',
                           'actual_owner_ui_witness_covered':count})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="NEW receipt path inside this work directory")
    args = parser.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = (args.output or WORK / ("final-public-verification-" + stamp + ".json")).resolve()
    if not output.is_relative_to(WORK) or output.exists():
        parser.error("Output must be a NEW path inside SSM work directory")
    try:
        result = verify()
    except VerificationFailure as error:
        result = {"schema": "SSM_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1", "status": "FAILED",
                  "at_utc": now(), "error": str(error), "production_mutations": False, "signed_urls_persisted": False}
    except Exception as error:
        result = {"schema": "SSM_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1", "status": "FAILED",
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
