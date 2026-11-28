#!/usr/bin/env python3
"""UNBOUND Dosug final verifier. No HTTP on import, help or local-only.
ROOT alone binds actual final inputs and enables the sole network gate.
Only an exclusive local PASS artifact is written; no production mutations.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

FINAL_INPUTS_BOUND = True
WORK = Path(__file__).resolve().parents[1]
REPO = WORK.parents[1]
REVIEWED_HELPER_SHA = "d581d9f79cab8671f3f6b91e89f87e2dc718e2601c093bf8ee2daa18d2afa11b"
SOURCE_RAW_SHA = "8070c3c66b8c32c91031fb92e6547296dac478b76a2161e25e09233ea440d33b"
OBS_RAW_SHA = "02bfadab6d40bd85f822447cbd1abd67051972105c016af2b806372b5d48f5c5"
SHA = re.compile(r"[0-9a-f]{64}")


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def local_path(value):
    p = Path(value)
    return (p if p.is_absolute() else
            (REPO if p.parts and p.parts[0] in {"work", "artifacts", "docs", "backend"} else WORK) / p).resolve()


def binary_ref(ref, pins):
    p = local_path(ref["path"])
    need(isinstance(ref["sha256"], str) and SHA.fullmatch(ref["sha256"]), "Invalid input SHA")
    raw = p.read_bytes()
    need(digest(raw) == ref["sha256"], "Bound input changed: " + p.name)
    need(str(p) not in pins or pins[str(p)] == ref["sha256"], "Conflicting input pin")
    pins[str(p)] = ref["sha256"]
    return raw


def ref(value, pins):
    return json.loads(binary_ref(value, pins))


def stable(pins):
    for p, expected in pins.items():
        need(digest(Path(p).read_bytes()) == expected, "Input or code changed during verification")


def normalized_native_row(row):
    """Only path resolution; historical field names/values remain literal."""
    result = dict(row, canonical_native=dict(row["canonical_native"]))
    result["canonical_native"]["path"] = str(local_path(row["canonical_native"]["path"]))
    result["historical_metadata_evidence"] = [dict(p, file=str(local_path(p["file"])))
                                               for p in row["historical_metadata_evidence"]]
    return result


def local_inputs(binding_path, binding_sha, ledger_path, ledger_sha):
    pins = {str(Path(__file__).resolve()): digest(Path(__file__).read_bytes())}
    cfg = ref({"path": str(binding_path), "sha256": binding_sha}, pins)
    need(cfg["ready_for_final_http"] is True, "Final actual binding not ready")
    need(cfg["reviewed_public_helper"]["sha256"] == REVIEWED_HELPER_SHA,
         "Helper code differs; independent review of a new version required")
    helper_path = local_path(cfg["reviewed_public_helper"]["path"])
    binary_ref(cfg["reviewed_public_helper"], pins)
    # Reviewed source has an if-main guard and no import-time HTTP. Never call its main/verify.
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("pinned_readonly_public_helpers", helper_path)
    h = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h)
    prior = ref(cfg["previous_final_verification"], pins)
    need(prior["status"] == "PASS_PUBLIC_SCOPE" and prior["verification_code_sha256"] == REVIEWED_HELPER_SHA,
         "Exact actual final-five PASS/code baseline required")
    need(prior["total_current_items"] == 4028 and prior["final_primary_media_count"] == 1442
         and prior["new_item_count"] == 265 and prior["new_primary_media_count"] == 13
         and prior["old_items_exact_RU_EN"] is True and prior["old_primary_bindings_and_timestamps_exact"] is True,
         "Post-final-five baseline scope differs")
    need(prior["new_generation_calls"] == prior["production_mutations"] == 0,
         "Unexpected prior mutation/generation scope")
    old = prior["global_public_census"]
    need(set(old) == {"items", "items_ru"} and len(old["items"]) == len(old["items_ru"]) == 4028,
         "Actual baseline RUEN census coverage")
    before = {r["id"]: r for r in old["items"]}
    need(len(before) == 4028 and set(before) == {r["id"] for r in old["items_ru"]}
         and sum(bool(r["primary_image"]) for r in before.values()) == 1442, "Baseline UUID/media arithmetic")
    ledger = ref({"path": str(ledger_path), "sha256": ledger_sha}, pins)
    need(ledger["status"] == "ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION"
         and ledger["baseline_sha256"] == cfg["previous_final_verification"]["sha256"]
         and ledger["production_method"] == "ordinary authenticated Owner UI only", "Frozen actual ledger required")
    need(all(ledger[k] == 0 for k in ("new_image_generation_calls", "existing_items_changed",
         "existing_images_replaced", "merges", "deletions", "deployments")), "Unexpected mutation scope")
    contract = ref(cfg["root_work_contract"], pins)
    need(cfg["root_work_contract"]["sha256"] == ledger["root_work_contract_sha256"]
         and contract["dataset"] == "dosug" and contract["new_image_generation"] == 0,
         "Actual ROOT authority contract differs")
    for extra in cfg["additional_input_pins"]:
        binary_ref(extra, pins) if extra.get("kind") == "binary" else ref(extra, pins)
    need(set(ledger["manufacturers"]) == set(ledger["logos"]) == {"dosug"}, "One actual maker/logo record required")
    maker = ledger["manufacturers"]["dosug"]
    maker_id = h.uuid(maker["manufacturer_id"])
    need(maker["status"] == "OWNER_UI_CREATED_AND_PUBLISHED_FIELDS_READ_BACK"
         and maker_id not in {r["manufacturer_id"] for r in before.values()}
         and maker_id not in {r["id"] for r in prior["public_references"]["manufacturers_ru"]}, "Actual new maker identity")
    adoption = ref(cfg["root_field_adoption"], pins)
    adopted = {r["candidate_id"]: r["catalogue_fields"] for r in adoption["fields"]}
    items = ledger["items"]
    approved = set(adopted)
    need(len(adoption["fields"]) == len(adopted) == len(items) > 0
         and approved == set(items) == set(cfg["approved_candidate_ids"])
         and len(cfg["approved_candidate_ids"]) == len(approved), "Exact ROOT-sealed cohort required")
    need(len({r["item_id"] for r in items.values()}) == len(items), "Actual item UUIDs missing/duplicated")
    for cid, row in items.items():
        f = row["expected_fields"]
        need(row["candidate_id"] == cid and row["dataset"] == "dosug" and h.uuid(row["item_id"]) not in before,
             "Wrong new item scope/UUID")
        need(row["status"] == "OWNER_UI_CREATED_PUBLISHED_EXACT_FORM_READBACK"
             and row["actual_owner_form_values_equal_to_sealed"] is True, "Actual published Owner form witness required")
        need(local_path(row["source_adoption_path"]) == local_path(cfg["root_field_adoption"]["path"])
             and row["source_adoption_sha256"] == cfg["root_field_adoption"]["sha256"]
             and f == adopted[cid] and set(f) == set(h.OWNER_FIELDS), "Exact19 actual ROOT adoption differs")
        need(f["manufacturer_id"] == row["manufacturer_id"] == maker_id and f["series_id"] is None
             and f["display_order"] == 0 and f["editorial_state"] == "published" and f["aliases"] == [], "Typed field/maker scope")
        need(all(f[k] is None for k in ("article_number", "issue_number", "release_date",
             "prototype_production_years", "prototype_production_years_source")), "Unadopted article/date/years")
        need(f["brand_id"] is None or f["brand_id"] in {b["id"] for b in prior["public_references"]["brands_ru"]}, "Unknown brand UUID")
        need(f["scale_id"] in {s["id"] for s in prior["public_references"]["scales_ru"] if s["denominator"] == 43}, "Scale43 required")
    # The final reviewed version is externally pinned: V2 was superseded by ROOT's
    # estate/sedan correction. No stale16-card count or documentary field plan is authority.
    ref(cfg["source_factual_review"], pins)
    need(cfg["source_originals"]["sha256"] == SOURCE_RAW_SHA
         and cfg["source_observations"]["sha256"] == OBS_RAW_SHA, "Original26/52 source pins differ")
    raw = [json.loads(r) for r in binary_ref(cfg["source_originals"], pins).splitlines() if r.strip()]
    obs = [json.loads(r) for r in binary_ref(cfg["source_observations"], pins).splitlines() if r.strip()]
    source_map = ref(cfg["source_map"], pins)
    need(len(raw) == 26 and len(obs) == 52 and set(source_map["source_to_cards"]) == {r["research_id"] for r in raw}, "All original26 dispositions required")
    need(source_map["external_source_to_cards"] == {"COMP-0020": ["DOS-DERIVED-2141-DACHA"]}, "Explicit external-derived source scope differs")
    need(approved <= {r["research_id"] for r in raw} | {"DOS-DERIVED-2141-DACHA"}, "New candidate outside ROOT original/derived scope")
    target_lists = list(source_map["source_to_cards"].values()) + list(source_map["external_source_to_cards"].values())
    need(all(isinstance(v, list) and len(v) == len(set(v)) for v in target_lists)
         and set().union(*(set(v) for v in target_lists)) == set(source_map["approved_candidate_ids"]) == approved,
         "HOLD/support/derived mapping does not cover actual cohort exactly")
    owner = ref(cfg["owner_readback"], pins)
    rows = sorted([{"id": r["item_id"], **{k: r["expected_fields"][k] for k in h.OWNER_FIELDS}} for r in items.values()], key=lambda r: r["id"])
    owner_hash = h.canonical_hash(rows)
    need(owner["status"] == "PASS_ACTUAL_AUTHENTICATED_OWNER19" and owner["actual_browser_authenticated_GET"] is True
         and owner["actual_normal_browser_addressbar_readonly_GET"] is True and owner["all_published"] is True,
         "Actual ordinary-browser Owner19 receipt required; expected-only proof refused")
    need(owner["checked_fields"] == list(h.OWNER_FIELDS) and owner["exact_fields_checked"] == len(items)
         and owner["mismatches"] == [] and len(owner["UUIDs"]) == len(items)
         and set(owner["UUIDs"]) == {r["item_id"] for r in items.values()}
         and owner["actual_owner_projection_sha256"] == owner["expected_exact_sealed_plan_projection_sha256"] == owner_hash,
         "Actual typed19 Owner projection differs")
    accepted = {}
    for adoption_ref in cfg["accepted_media_adoptions"]:
        a = ref(adoption_ref, pins)
        need(a["status"] == "ROOT_ACCEPTED_EXISTING_OWN_NATIVE_BASE_VEHICLE_REUSE" and a["root_visual_scope"] and a["targets"], "ROOT FULL physical media adoption required")
        for row in a["targets"]:
            need(row["candidate_id"] not in accepted, "Duplicate accepted media target")
            accepted[row["candidate_id"]] = (adoption_ref, row)
    media = ledger["media"]
    need(set(media) == set(accepted) <= approved, "Explicit final0-or-N media union differs")
    need(len({m["media_id"] for m in media.values()}) == len(media), "Duplicate new media UUID")
    native_checks = {}
    old_media = {r["primary_image"]["media_id"] for r in before.values() if r["primary_image"]}
    for cid, op in media.items():
        ar, row = accepted[cid]
        need(op["candidate_id"] == cid and op["dataset"] == "dosug" and op["item_id"] == items[cid]["item_id"] == row["target_actual_uuid"]
             and h.uuid(op["media_id"]) not in old_media, "Actual target/media identity differs")
        need(op["status"] in h.MEDIA_TERMINAL and op["actual_owner_original_sha_verified"] is True
             and op["image_kind"] == "illustration" and op["granularity"] == "base_vehicle"
             and SHA.fullmatch(op["selection_fingerprint"]) and SHA.fullmatch(op["publication_fingerprint"]), "Actual terminal media witness required")
        need(op["source_item_id"] == row["source_item_id"] and op["source_media_id"] == row["source_media_id"]
             and op["original_sha256"] == row["source_original_sha256"]
             and local_path(op["source_adoption_path"]) == local_path(ar["path"])
             and op["source_adoption_sha256"] == ar["sha256"], "Actual upload differs from ROOT adopted native")
        native_checks[cid] = h.lineage(dict(op, native_path=str(local_path(op["native_path"]))), normalized_native_row(row), before, pins)
    own = ref(cfg["own_logo_source_adoption"], pins)["logo"]
    logo = ledger["logos"]["dosug"]
    need(own["root_FULL_seen"] is True and own["decision"] == "ACCEPT_OWN_USER_SUPPLIED_RU_LOGO_FOR_BOTH_LOCALES", "ROOT own-logo adoption required")
    binary_ref({"path": own["path"], "sha256": own["sha256"]}, pins)
    need(logo["target_kind"] == "manufacturer" and logo["target_id"] == maker_id and logo["state"] == "succeeded"
         and logo["status"] == "OWNER_UI_LOGO_ACTIVE_SHA_EXACT" and logo["actual_owner_original_sha_verified"] is True
         and logo["rights_confirmed"] is True and logo["actual_owner_original_sha256"] == own["sha256"], "Actual own-logo original witness differs")
    logo_ref = cfg["logo_public_reference"]
    logo_body = h.pointer(ref(logo_ref["receipt"], pins), logo_ref["pointer"])
    need(logo_ref["owner_original_sha256"] == own["sha256"] and logo_body["status"] == 200
         and 0 < logo_body["dimensions"][0] <= 960 and 0 < logo_body["dimensions"][1] <= 640 and logo_body["bytes"] > 0 and SHA.fullmatch(logo_body["sha256"]), "Actual previous public logo reference required")
    stable(pins)
    return dict(h=h, cfg=cfg, ledger=ledger, prior=prior, items=items, before=before, maker=maker,
                media=media, approved=approved, native_checks=native_checks, owner_hash=owner_hash, logo_body=logo_body, pins=pins)


def verify(x):
    h = x["h"]; items = x["items"]; media = x["media"]; maker = x["maker"]
    receipts = []; recoveries = []; bodies = []; census = {}; refs = {}; details = []
    by_uid = {r["item_id"]: c for c, r in items.items()}
    for locale, key in (("ru", "items_ru"), ("en", "items")):
        raw, rs = h.paged("/items", locale, recoveries); receipts += rs
        rows = sorted(map(h.projection, raw), key=lambda r: r["id"]); current = {r["id"]: r for r in rows}
        old = {r["id"]: r for r in x["prior"]["global_public_census"][key]}
        need(len(rows) == 4028 + len(items) and set(current) == set(old) | set(by_uid)
             and all(current[u] == r for u, r in old.items()), "Old4028 exact RUEN fields/timestamps/media changed")
        need(sum(bool(r["primary_image"]) for r in rows) == 1442 + len(media), "Primary reference arithmetic differs")
        for uid, cid in by_uid.items():
            r = current[uid]; h.new_public_fields(r, items[cid]["expected_fields"], maker, locale)
            im = r["primary_image"]
            if cid not in media:
                need(im is None, "Unapproved new image")
            else:
                need(im and im["media_id"] == media[cid]["media_id"] and [im["width"], im["height"]] == [960, 640]
                     and im["media_type"] == "image/webp" and im["content_kind"] == "prototype_illustration"
                     and im["prototype_granularity"] == "base_vehicle", "New gallery binding metadata differs")
        census[key] = rows
    for locale in ("ru", "en"):
        for endpoint in ("brands", "scales", "series", "manufacturers"):
            raw, rs = h.paged("/" + endpoint, locale, recoveries); receipts += rs
            old = {r["id"]: r for r in x["prior"]["public_references"][endpoint + "_" + locale]}
            actual = {r["id"]: r for r in raw}
            need(set(actual) == set(old) | ({maker["manufacturer_id"]} if endpoint == "manufacturers" else set())
                 and all({k: actual[u][k] for k in r} == r for u, r in old.items()), "Old reference set/projection differs")
            refs[endpoint + "_" + locale] = [{k: v for k, v in r.items() if k != "logo_url"} for r in raw]
    maker_checks = []
    for locale in ("ru", "en"):
        doc, rec = h.get_json("/manufacturers/" + maker["manufacturer_id"], locale, None, recoveries); receipts.append(rec)
        m = doc["manufacturer"]
        # Actual API detail contract: nested response uses default0; aggregate is top-level.
        need(doc["item_count"] == len(items) and m["item_count"] == 0 and m["series_count"] == 0 and doc["series"] == [], "New maker aggregate/series differs")
        need(m["id"] == maker["manufacturer_id"] and m["name"] == m["display_name"] == maker["display_name_" + locale]
             and m["description"] == maker["description_" + locale] and m["logo_url"], "New localized maker fields/logo differ")
        raw, body = h.fetch(m["logo_url"], "Dosug own logo", locale, recoveries); expected = x["logo_body"]
        need(body["content_type"] == "image/webp" and body["sha256"] == expected["sha256"] and body["bytes"] == expected["bytes"], "Fresh own logo bytes differ")
        with h.Image.open(h.BytesIO(raw)) as im:
            im.load(); need(im.format == "WEBP" and list(im.size) == expected["dimensions"]
                            and not im.getexif() and not im.info.get("exif") and not im.info.get("xmp"), "Own logo decode gate")
            body.update(dimensions=list(im.size), decoded_format="WEBP")
        bodies.append(body); maker_checks.append({"locale": locale, "public_projection": {k: v for k, v in m.items() if k != "logo_url"}, "item_count": doc["item_count"]})
    need(bodies[0]["sha256"] == bodies[1]["sha256"], "RUEN logo identity differs")
    for locale, key in (("ru", "items_ru"), ("en", "items")):
        listed = {r["id"]: r for r in census[key]}
        for uid, cid in sorted(by_uid.items()):
            doc, rec = h.get_json("/items/" + uid, locale, None, recoveries); receipts.append(rec)
            p = h.projection(doc); target = listed[uid]; pair = None
            if cid in media:
                need([p["primary_image"]["width"], p["primary_image"]["height"]] == [1536, 1024], "Detail image dimensions")
                p["primary_image"]["width"] = 960; p["primary_image"]["height"] = 640
            need(p == target, "New detail/census stable projection differs")
            if cid in media:
                g, gr = h.get_json("/items", locale, {"manufacturer_id": maker["manufacturer_id"], "q": target["name"], "page": 1, "page_size": 100}, recoveries); receipts.append(gr)
                exact = [r for r in g["items"] if r["id"] == uid]
                need(len(exact) == 1 and h.projection(exact[0]) == target, "Fresh gallery target differs")
                gb = h.image_body(exact[0]["primary_image"]["url"], "Dosug gallery " + uid, locale, [960, 640], recoveries)
                fresh, dr = h.get_json("/items/" + uid, locale, None, recoveries); receipts.append(dr)
                fp = h.projection(fresh); fp["primary_image"]["width"] = 960; fp["primary_image"]["height"] = 640
                need(fp == target, "Refreshed detail binding moved")
                db = h.image_body(fresh["primary_image"]["url"], "Dosug detail " + uid, locale, [1536, 1024], recoveries)
                bodies += [gb, db]; pair = {"gallery": gb, "detail": db}
            details.append({"candidate_id": cid, "item_id": uid, "locale": locale, "public_projection_exact": True, "image_bodies": pair})
    for cid in media:
        pair = [r["image_bodies"] for r in details if r["candidate_id"] == cid]
        need(len(pair) == 2 and all(pair[0][k]["sha256"] == pair[1][k]["sha256"] for k in ("gallery", "detail")), "RUEN image body identity differs")
    stable(x["pins"])
    return {"status": "PASS_PUBLIC_SCOPE", "global_public_census": census, "public_references": refs,
            "new_detail_checks": details, "maker_checks": maker_checks, "decoded_body_receipts": bodies,
            "request_receipts": receipts, "transport_recoveries": recoveries,
            "old_items_exact_RU_EN": True, "old_primary_bindings_and_timestamps_exact": True,
            "new_item_count": len(items), "total_current_items": 4028 + len(items), "new_primary_media_count": len(media),
            "final_primary_media_count": 1442 + len(media), "new_image_gaps": sorted(x["approved"] - set(media)),
            "unique_reused_native_originals": len({r["original_sha256"] for r in media.values()}),
            "local_native_identity_checks": x["native_checks"], "Owner19_projection_sha256": x["owner_hash"],
            "JSON_GET_count": len(receipts), "decoded_image_body_GET_count": len(bodies),
            "total_successful_GET_count": len(receipts) + len(bodies), "atomic_database_snapshot_claim": False,
            "public_field_scope": "Public DTO fields are distinct from separately witnessed actual Owner19; canonicalname/descriptions/order/editorial/yearssource are not public item DTO claims.",
            "new_generation_calls": 0, "signed_urls_persisted": False,
            "authentication_or_cookies_used": False, "production_mutations": 0}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("binding", "ledger"):
        p.add_argument("--" + name, type=Path, required=True)
        p.add_argument("--" + name + "-sha", required=True)
    p.add_argument("--local-only", action="store_true")
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    need(a.local_only or FINAL_INPUTS_BOUND, "HTTP gate remains False; ROOT final actual review/binding required")
    x = local_inputs(a.binding, a.binding_sha, a.ledger, a.ledger_sha)
    if a.local_only:
        print(json.dumps({"status": "PASS_LOCAL_ACTUAL_INPUTS_ONLY", "HTTP_requests": 0, "items": len(x["items"]), "media": len(x["media"])})); return
    need(a.output is not None and a.output.resolve().is_relative_to(WORK) and not a.output.exists(), "New exclusive work output required")
    started = now(); result = verify(x)
    result.update(schema="DOSUG_FINAL_ANONYMOUS_VERIFICATION_DRAFT_V1", started_at_utc=started, completed_at_utc=now(),
                  baseline_sha256=x["cfg"]["previous_final_verification"]["sha256"],
                  binding_sha256=a.binding_sha, frozen_ledger_sha256=a.ledger_sha,
                  verification_code_sha256=x["pins"][str(Path(__file__).resolve())], input_pins=x["pins"])
    stable(x["pins"])
    with a.output.open("xb") as f:
        f.write((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode())
    print(json.dumps({k: result[k] for k in ("status", "new_item_count", "new_primary_media_count", "total_current_items", "final_primary_media_count")}))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, KeyError, ValueError, TypeError, OSError) as error:
        raise SystemExit("VERIFICATION_REFUSED: " + str(error)) from None
