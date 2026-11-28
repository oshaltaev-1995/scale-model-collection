"""ICV Models offline guards: real sealed fields and explicitly synthetic publication.

No HTTP is possible. Actual reviewed JSON paging/projections/WebP decoding run
against an in-memory byte transport inside deleted temporary directories. The
88 Owner/UUID records in ordinary fixtures are synthetic, never public proof.
--require-actual-inputs additionally validates real frozen inputs, without HTTP.
"""
from pathlib import Path
from datetime import datetime, timezone
from types import SimpleNamespace
from urllib.parse import urlsplit, parse_qs
import argparse
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import tempfile
from PIL import Image

W = Path(__file__).resolve().parent
FRAMEWORK_SHA = "4d2dc4307fdf33784ed9a6d8e4fa346e4e27aec77b66fa07f8238ec37dec6f0b"
REVIEWED_UNBOUND_ADAPTER_SHA = "21d83e4da19ede15f5db4afba4d743ad60c6b2bd4d87648c79d744b48ce92e95"
FIELDS_SHA = "1096bf654bc579a99777d9d282619fd8eca45aa003df9cbcd165dad9f028ebac"
load = lambda name: json.loads((W / name).read_text())
digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
hash_bytes = lambda raw: hashlib.sha256(raw).hexdigest()
TEST_START_SHA = digest(Path(__file__))
adapter_bytes = (W / "capture_and_verify_public.py").read_bytes()
assert hash_bytes(adapter_bytes.replace(b"FINAL_HTTP_REVIEWED = True", b"FINAL_HTTP_REVIEWED = False", 1)) == REVIEWED_UNBOUND_ADAPTER_SHA
ADAPTER_SHA = hash_bytes(adapter_bytes)
assert digest(W / "verify_public_result.py") == FRAMEWORK_SHA
assert digest(W / "capture_and_verify_public.py") == ADAPTER_SHA
assert digest(W / "sealed-final-fields.json") == FIELDS_SHA
spec = importlib.util.spec_from_file_location("icv_pure_offline", W / "verify_public_result.py")
v = importlib.util.module_from_spec(spec); spec.loader.exec_module(v)
spec = importlib.util.spec_from_file_location("icv_adapter_offline", W / "capture_and_verify_public.py")
adapter = importlib.util.module_from_spec(spec); spec.loader.exec_module(adapter)
h = v.reviewed_public_helpers()  # definitions-only import, no request
args = argparse.ArgumentParser()
args.add_argument("--require-actual-inputs", action="store_true")
args = args.parse_args()
checks = []


def check(name, operation, reject=False):
    try:
        operation()
    except (v.VerificationFailure, h.VerificationFailure, AssertionError, KeyError, ValueError) as error:
        if not reject:
            raise
        checks.append({"name": name, "status": "PASS_REJECTED", "exception_type": type(error).__name__})
    else:
        assert not reject, name + " was unexpectedly accepted"
        checks.append({"name": name, "status": "PASS_ACCEPTED"})


def changed(document, path, value):
    result = copy.deepcopy(document); node = result
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    return result


sealed = load("sealed-final-fields.json")
source = load("root-final-source-disposition.json")
b = load("preflight-public-catalogue.json")
plan = {"status": sealed["status"], "rows": sealed["items"]}
disposition = {**source, "hold_source_ids": source["no_new_card_source_ids"]}
expected = v.source_scope(plan, disposition, b)
assert len(expected) == 88 and len(v.SOURCE_IDS) == 134
assert len(source["no_new_card_source_ids"]) == 46 and len([r for r in source["source_to_cards"].values() if r]) == 88
assert all(source["source_to_cards"][c] == ([c] if c in expected else []) for c in v.SOURCE_IDS)
assert b["total"] == len(b["items"]) == len(b["items_ru"]) == 3628 and b["primary_media_reference_count"] == 1365
assert len(b["manufacturer_details_ru_en"]) == 56 and len(b["generic_manufacturer_listing"]) == 19
assert len(b["series_en"]) == len(b["series_ru"]) == 14
assert digest(W / "preflight-public-catalogue.json") == v.BASELINE_SHA256

# Reconstruct every sealed field independently from the two exact proposals.
proposed = {}
for name, pin in sealed["proposal_sha256"].items():
    assert digest(W / name) == pin
    for row in load(name)["items"]:
        assert row["candidate_id"] not in proposed
        proposed[row["candidate_id"]] = row["catalogue_fields"]
assert set(proposed) == set(expected) and sealed["root_common_template_deltas"] == [{"field":"manufacturer_id","old":None,"new":v.MAKER,"reason":"Actual normalUI newlypublished manufacturer binding, all88."}]
proposal_deltas = sealed["root_common_template_deltas"]
for f in proposed.values(): f["manufacturer_id"] = v.MAKER
assert all(set(f) == set(v.OWNER_FIELDS) and f == proposed[c] for c,f in expected.items())
check("actual88x19 exactly independently pinned proposal only maker binding delta", lambda:None)
check("actual88 sources to88 approved cards exact source relation accepted", lambda: v.source_scope(plan, disposition, b))
check("missing slash-code source row rejected", lambda: v.source_scope(plan, changed(disposition, ["source_to_cards"], {k:r for k,r in source["source_to_cards"].items() if k != "ICV-CAND-0002"}), b), True)
check("held source still creating card rejected", lambda: v.source_scope(plan, changed(disposition, ["hold_source_ids"], ["ICV-CAND-0002"]), b), True)
for field, value in [("article_number", "UNVERIFIED-CODE"), ("release_date", "2026-11-28"), ("series_id", "wrong"), ("brand_id", "unknown"), ("manufacturer_id", "wrong")]:
    check("unapproved " + field + " rejected", lambda k=field, x=value: v.source_scope(changed(plan, ["rows", 0, "fields", k], x), disposition, b), True)

ledger = {"status": "ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION", "publication_scope_sealed": True,
          "manufacturer": {"id": v.MAKER}, "series_created": 0, "generation_calls": 0,
          "items": [{"candidate_id": c, "id": f"00000000-0000-4000-8000-{i:012d}", "published_status_observed": True} for i, c in enumerate(expected, 1)], "media": {}}
mapping = v.actual_card_scope(ledger, expected); inverse = {uid:c for c,uid in mapping.items()}
icvs = [[uid, *[expected[inverse[uid]][k] for k in v.OWNER_FIELDS]] for uid in sorted(inverse)]
owner_sha = hash_bytes(json.dumps(icvs, ensure_ascii=False, separators=(",", ":")).encode())
owner = {"fixture_kind": "SYNTHETIC_NOT_ACTUAL_OWNER_EVIDENCE", "actual_browser_authenticated_GET": True,
         "mismatches": [], "checked_fields": list(v.OWNER_FIELDS), "exact_fields_checked": len(expected),
         "UUIDs": list(mapping.values()), "actual_owner_projection_sha256": owner_sha,
         "expected_exact_sealed_plan_projection_sha256": owner_sha}
check("explicitly synthetic complete88 Owner19 accepted", lambda: v.owner_scope(owner, expected, mapping))
check("absent Owner rejected", lambda: v.owner_scope(None, expected, mapping), True)
check("changed Owner hash rejected", lambda: v.owner_scope(changed(owner, ["actual_owner_projection_sha256"], "0" * 64), expected, mapping), True)
check("partial actual UUID roster rejected", lambda: v.actual_card_scope(changed(ledger, ["items"], ledger["items"][:-1]), expected), True)
check("duplicate target UUID rejected", lambda: v.actual_card_scope(changed(ledger, ["items", 1, "id"], ledger["items"][0]["id"]), expected), True)
check("generation rejected", lambda: v.actual_card_scope(changed(ledger, ["generation_calls"], 1), expected), True)
check("explicit zero media accepted", lambda: v.media_scope([], {}, mapping, b, {}))
check("extra zero-scope adoption rejected", lambda: v.media_scope([], {}, mapping, b, {"extra": {}}), True)
check("pure framework entrypoint refuses HTTP", v.verify, True)
saved_gate = adapter.FINAL_HTTP_REVIEWED
adapter.FINAL_HTTP_REVIEWED = False
check("unreviewed capture adapter refuses HTTP", adapter.main, True)
adapter.FINAL_HTTP_REVIEWED = saved_gate


def image_bytes(size, fmt, transparent=False):
    im = Image.new("RGBA" if transparent else "RGB", size, (0, 0, 0, 0) if transparent else (26, 40, 52))
    if transparent:
        im.putpixel((size[0] // 2, size[1] // 2), (120, 30, 20, 255))
    stream = io.BytesIO(); im.save(stream, format=fmt, lossless=True)
    return stream.getvalue()


def fixture_item(cid, locale):
    f = expected[cid]
    r = {k:f[k] for k in ["article_number", "issue_number", "prototype_model", "prototype_production_years", "colour_name", "release_date", "aliases"]}
    r.update(id=mapping[cid], name=f["display_name_" + locale], manufacturer_id=v.MAKER,
             manufacturer_name="ICV Models", created_at="2026-11-28T00:00:00Z", updated_at="2026-11-28T00:00:00Z",
             merged_into_id=None, merged_at=None, series=None, primary_image=None)
    r["brand"] = next(({"id":x["id"], "name":x["name"]} for x in b["brands"] if x["id"] == f["brand_id"]), None)
    r["scale"] = next({k:x[k] for k in ["id", "denominator", "display_name"]} for x in b["scales"] if x["id"] == f["scale_id"])
    return r


def unproject(row, detail=False):
    row = copy.deepcopy(row)
    row["manufacturer"] = {"id":row.pop("manufacturer_id"), "name":row.pop("manufacturer_name")}
    if row["primary_image"]:
        row["primary_image"].update(url="fixture://" + ("detail/" if detail else "gallery/") + row["id"])
        if detail:
            row["primary_image"].update(width=1536, height=1024)
    return row


class MemoryBackend:
    def __init__(self, media, logo_body, options):
        self.options, self.calls, self.image_calls = options, [], []
        self.media, self.logo_body = media, logo_body
        self.gallery_body = image_bytes((960, 640), "WEBP")
        self.detail_body = image_bytes((1535 if options.get("bad_detail_body") else 1536, 1024), "WEBP")
        self.meta = load("manufacturer-plan.json")
        self.rows = {loc:copy.deepcopy(b[key]) + [fixture_item(c, loc) for c in expected] for loc,key in [("en", "items"), ("ru", "items_ru")]}
        for locale, rows in self.rows.items():
            for cid, rec in media.items():
                next(r for r in rows if r["id"] == mapping[cid])["primary_image"] = {"media_id":rec["media_id"], "media_type":"image", "width":960, "height":640, "view_type":None, "content_kind":"prototype_illustration", "prototype_granularity":"base_vehicle", "alt_text":None, "attribution_required":False, "public_attribution":None}
            if options.get("old_change"):
                rows[0]["updated_at"] = "UNAPPROVED_OLD_TIMESTAMP"
            if options.get("wrong_new_uuid"):
                rows[-1]["id"] = "99999999-9999-4999-4699-999999999999"

    def fetch(self, url, *, label, locale="en"):
        self.calls.append((urlsplit(url).path, locale))
        if url.startswith("fixture://"):
            self.image_calls.append(url)
            raw = self.logo_body if url == "fixture://logo" else self.detail_body if url.startswith("fixture://detail/") else self.gallery_body
            content_type = "image/webp"
        else:
            assert url.startswith(h.API + "/"), "Unmocked request forbidden"
            suffix = url[len(h.API):]; parsed = urlsplit(suffix); path = parsed.path; q = parse_qs(parsed.query)
            if path.startswith("/items/"):
                obj = unproject(next(r for r in self.rows[locale] if r["id"] == path.split("/")[-1]), detail=True)
            elif path.startswith("/manufacturers/"):
                uid = path.split("/")[-1]
                if uid == v.MAKER:
                    f = {"id":uid, "name":self.meta["display_name_" + locale], "display_name":self.meta["display_name_" + locale], "description":self.meta["description_" + locale], "created_at":"fixture", "updated_at":"fixture", "logo_source_url":None, "logo_attribution":None, "item_count":0, "series_count":0, "is_catalogue_placeholder":False, "logo_url":"fixture://logo"}
                    obj = {"manufacturer":f, "item_count":len(expected), "series":[]}
                else:
                    old = next(r for r in b["manufacturer_details_ru_en"] if r["locale"] == locale and r["manufacturer"]["id"] == uid)
                    f = copy.deepcopy(old["manufacturer"]); f["logo_url"] = "fixture://old-logo" if f.pop("public_logo_present") else None
                    obj = {"manufacturer":f, "item_count":old["item_count"], "series":[r for r in b["series_" + locale] if r["manufacturer_id"] == uid]}
            else:
                if path == "/items":
                    rows = self.rows[locale]
                    if "q" in q:
                        rows = [r for r in rows if r["manufacturer_id"] == v.MAKER and r["name"] == q["q"][0]]
                    rows = [unproject(r) for r in rows]
                    if "q" in q and self.options.get("wrong_gallery"):
                        rows[0]["primary_image"]["media_id"] = "WRONG_GALLERY_MEDIA"
                elif path == "/series":
                    rows = copy.deepcopy(b["series_" + locale])
                    if self.options.get("old_series_change"):
                        rows[0]["manufacturer_id"] = "WRONG_OLD_SERIES_OWNER"
                elif path in ["/brands", "/scales"]:
                    rows = copy.deepcopy(b[path[1:]])
                elif path == "/manufacturers":
                    rows = copy.deepcopy(b["generic_manufacturer_listing"]) + [{"id":v.MAKER}]
                else:
                    raise AssertionError("Unmocked API path: " + path)
                page = int(q.get("page", ["1"])[0]); size = int(q.get("page_size", ["100"])[0])
                obj = {"total":len(rows), "page":page, "items":rows[(page - 1) * size:page * size]}
            raw = json.dumps(obj, ensure_ascii=False).encode(); content_type = "application/json"
        return raw, {"offline_fixture":True, "http_status":200, "bytes":len(raw), "content_type":content_type, "sha256":hash_bytes(raw), "authenticated":False, "signed_url_persisted":False}


def full_pipeline(media_count=0, **options):
    with tempfile.TemporaryDirectory(prefix="icv-offline-pipeline-") as td:
        tw = Path(td)
        for name in adapter.MANDATORY:
            path = W / name
            (tw / name).write_bytes(path.read_bytes() if path.exists() else b'{"explicit_missing_current_proof_stub_for_mock_only":true}')
        intake = load("input-integrity.json")
        for row in intake["members"]:
            name = "research-input/" + row["path"]; dest = tw / name
            dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes((W / name).read_bytes())
        approved, media, adoptions, trace = [], {}, {}, []
        donors = [r for r in b["items"] if r["primary_image"]]
        native = image_bytes((1536, 1024), "PNG"); native_path = tw / "SYNTHETIC-NOT-A-MODEL-NATIVE.png"; native_path.write_bytes(native)
        for ordinal, cid in enumerate(list(expected)[:media_count]):
            donor = donors[ordinal]; original_sha = hash_bytes(native); source_media = donor["primary_image"]["media_id"]
            p = {"candidate_id":cid, "target_actual_uuid":mapping[cid], "source_item_id":donor["id"], "source_media_id":source_media, "source_original_sha256":original_sha, "upload_path":str(native_path), "content_kind":"prototype_illustration", "prototype_granularity":"base_vehicle", "rights_basis":"generated", "new_generation_allowed":False}
            a = {"target_item_id":mapping[cid], "media_id":f"11111111-1111-4111-8111-{ordinal:012d}", "source_item_id":donor["id"], "source_media_id":source_media, "original_sha256":original_sha, "published_status_observed":True, "actual_owner_original_sha_witness":True}
            proof = {"fixture_kind":"SYNTHETIC_NOT_ACTUAL_OWNER_WITNESS", "target_item_id":donor["id"], "media_id":source_media, "original_sha256":original_sha, "state":"draft" if options.get("proof_draft") else "published", "actual_owner_original_sha_witness":not options.get("proof_witness_false")}
            proof_file = tw / ("synthetic-proof-" + str(ordinal) + ".json"); proof_file.write_text(json.dumps(proof))
            t = {"source_item_id":donor["id"], "source_media_id":source_media, "canonical_native":{"path":str(native_path), "sha256":original_sha}, "historical_metadata_evidence":[{"file":str(proof_file), "file_sha256":digest(proof_file), "pointer":"", "fields":{"media_id":source_media, "target_item_id":donor["id"], "original_sha256":original_sha}, "proof_kind":"UNKNOWN" if options.get("proof_unknown") else "RETAINED_COMPLETED_OWNER_UI_ORIGINAL_SHA_WITNESS_TO_CURRENT_MEDIA_UUID"}]}
            approved.append(p); media[cid] = a; adoptions[cid] = {"accepted":True, **{k:p[k] for k in ["source_item_id", "source_media_id", "source_original_sha256"]}}; trace.append(t)
        logo_doc = copy.deepcopy(load("own-logos-and-names-preflight.json"))
        logo = next(r for r in logo_doc["source_assets"] if r["locale_file"] == "ru")
        logo_body = image_bytes(tuple(logo["expected_logo_dimensions"]), "WEBP", transparent=True)
        logo.update(expected_logo_sha256=hash_bytes(logo_body), expected_logo_byte_size=len(logo_body))
        synthetic_logo_owner = {"fixture_kind":"SYNTHETIC_NOT_ACTUAL_OWNER_PROOF", "state":"succeeded",
            "actual_owner_original_sha_verified":True,"target_id":v.MAKER,"target_kind":"manufacturer",
            "actual_owner_original_sha256":logo["source_sha256"],"operation_id":"synthetic-logo-operation",
            "logo_id":"synthetic-logo-id","history_version_count":1,"filechooser_setFiles_calls":1,"save_activate_clicks":1}
        docs = {"owner-final-readback.json":None if options.get("missing_owner") else owner, "approved-existing-image-plan.json":{"rows":approved}, "root-media-visual-adoptions.json":{"adoptions":adoptions}, "existing-native-source-trace-final.json":{"rows":trace}, "own-logos-and-names-preflight.json":logo_doc, "logo-actual-owner-activation.json":synthetic_logo_owner}
        for name, document in docs.items():
            (tw / name).write_text(json.dumps(document, ensure_ascii=False))
        fl = copy.deepcopy(ledger); fl["logo"] = synthetic_logo_owner; fl["media"] = {} if options.get("partial_media") else media
        if options.get("framework_change"):
            with (tw / "verify_public_result.py").open("a") as stream:
                stream.write("\n# simulated changed reviewed source\n")
        proposal_name="publication-field-proposal88-unbound.json"
        (tw/proposal_name).write_bytes((W/proposal_name).read_bytes())
        active_receipts=[]
        if media:
            receipt_name="SYNTHETIC-media-receipt.json"
            (tw/receipt_name).write_text(json.dumps({"fixture_kind":"SYNTHETIC_NOT_OWNER_PROOF","media":media}))
            active_receipts=[{"path":receipt_name,"candidate_ids":list(media)}]
        cfg={"schema":"ICV_ROOT_FINAL_VERIFICATION_BINDING_V1","manufacturer_id":v.MAKER,
             "capture_adapter_sha256":ADAPTER_SHA,"framework_sha256":FRAMEWORK_SHA,"baseline_sha256":v.BASELINE_SHA256,
             "field_proposal_path":proposal_name,"root_field_amendments":[],"media_receipts":active_receipts,
             "expected_counts":{"cards":len(expected),"media_bindings":len(approved),
                                "unique_originals":len({p["source_original_sha256"]for p in approved}),"gaps":len(expected)-len(approved)}}
        if options.get("missing_media_receipts"): cfg["media_receipts"] = []
        if options.get("wrong_binding_counts"): cfg["expected_counts"]["cards"] -= 1
        if options.get("wrong_binding_maker"): cfg["manufacturer_id"] = "99999999-9999-4999-8999-999999999999"
        (tw/"final-verification-binding.json").write_text(json.dumps(cfg))
        names = set(adapter.MANDATORY) | {proposal_name} | {r["path"]for r in active_receipts} | {"research-input/" + r["path"] for r in intake["members"]}
        fl["final_verification_inputs"] = {name:digest(tw / name) for name in names}
        (tw / "production-mutation-ledger.json").write_text(json.dumps(fl))
        if options.get("source_pin_change"):
            (tw / "sealed-final-fields.json").write_text("changed after pin")
        fake = MemoryBackend(media, logo_body, options)
        old_work, old_import, old_sha, old_gate = adapter.W, adapter.importlib, adapter.sha, adapter.FINAL_HTTP_REVIEWED
        old_helper = v.reviewed_public_helpers
        old_fetch, old_get, old_urlopen = h.fetch_bytes, h.get_json, h.urlopen
        adapter.W = tw; adapter.FINAL_HTTP_REVIEWED = True; v.reviewed_public_helpers = lambda:h
        adapter.importlib = SimpleNamespace(util=SimpleNamespace(spec_from_file_location=lambda *a:SimpleNamespace(loader=SimpleNamespace(exec_module=lambda m:None)), module_from_spec=lambda s:v))
        h.fetch_bytes = fake.fetch
        h.urlopen = lambda *a, **k: (_ for _ in ()).throw(AssertionError("NETWORK FORBIDDEN"))
        runtime_bytes = (W / "capture_and_verify_public.py").read_bytes(); runtime_reads = [0]
        if options.get("runtime_change"):
            def changing_sha(raw):
                if raw == runtime_bytes:
                    runtime_reads[0] += 1
                    if fake.calls:
                        return "f" * 64
                return old_sha(raw)
            adapter.sha = changing_sha
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                adapter.main()
            result = json.loads((tw / "final-public-verification-actual.json").read_text())
            assert result["status"] == "PASS_PUBLIC_SCOPE" and result["new_item_count"] == len(expected)
            assert result["new_primary_media_count"] == media_count and len(result["remaining_image_gap_candidate_ids"]) == len(expected) - media_count
            assert len(result["detail_checks"]) == 2 * len(expected) and len(result["maker_checks"]) == 58
            assert len(fake.image_calls) == 2 + 4 * media_count
            assert len(result["request_receipts"]) == len(fake.calls) - len(fake.image_calls)
            assert result["old_items_exact_RU_EN"] is True
            assert all(r["body"]["decoded"] for r in result["logo_checks"])
            if media_count:
                assert all(body[k]["decoded"] for r in result["detail_checks"] if (body := r["image_bodies"]) for k in ["gallery", "detail"])
            return {"mock_json_or_body_calls":len(fake.calls), "decoded_image_bodies":len(fake.image_calls)}
        finally:
            adapter.W, adapter.importlib, adapter.sha, adapter.FINAL_HTTP_REVIEWED = old_work, old_import, old_sha, old_gate
            v.reviewed_public_helpers = old_helper
            h.fetch_bytes, h.get_json, h.urlopen = old_fetch, old_get, old_urlopen


check("full actual88-source pipeline mock zero media reaches final PASS", lambda: full_pipeline(0))
check("full actual88-source pipeline mock N2 reaches PASS with real WebP decoding and native rehash", lambda: full_pipeline(2))
for name, media_count, options in [
    ("missing Owner", 0, {"missing_owner":True}),
    ("changed pinned source", 0, {"source_pin_change":True}),
    ("changed reviewed framework code", 0, {"framework_change":True}),
    ("changed runtime digest at terminal guard", 0, {"runtime_change":True}),
    ("wrong new public UUID", 0, {"wrong_new_uuid":True}),
    ("old public timestamp changed", 0, {"old_change":True}),
    ("old series ownership changed", 0, {"old_series_change":True}),
    ("partial nonzero media", 1, {"partial_media":True}),
    ("wrong JIT gallery media UUID", 1, {"wrong_gallery":True}),
    ("decoded detail body wrong dimensions", 1, {"bad_detail_body":True}),
    ("native Owner proof witness false", 1, {"proof_witness_false":True}),
    ("native Owner proof draft", 1, {"proof_draft":True}),
    ("unknown native proof kind", 1, {"proof_unknown":True}),
    ("more than root-permitted two media bindings", 3, {}),
    ("nonzero media without pinned Owner receipt coverage", 1, {"missing_media_receipts":True}),
    ("binding counts disagree with actual complete scope", 0, {"wrong_binding_counts":True}),
    ("binding manufacturer differs from actual root maker", 0, {"wrong_binding_maker":True}),
]:
    check("full pipeline rejects " + name, lambda n=media_count, o=options: full_pipeline(n, **o), True)

# Actual three root-adopted original bytes and literal current-media proofs;
# target UUID/publication is deliberately not inferred from this native-only check.
current_native_plan = load("existing-image-proposals2-current-baseline.json")["rows"]
assert len(current_native_plan) == 2
check("actual two root-adopted native PNG bytes and literal current lineage accepted",
      lambda: v.native_original_scope(current_native_plan, load("existing-native-source-trace-current2.json")["rows"]))

actual_inputs = None
if args.require_actual_inputs:
    real = adapter.local_inputs()
    actual_inputs = {"ledger_sha256":real["ledger_sha"], "owner19_projection_sha256":real["owner_sha"],
                     "cards":len(real["mapping"]), "media_bindings":len(real["approved"]),
                     "unique_native_originals":real["actual_counts"]["unique_originals"], "gaps":len(real["gaps"])}
    check("actual final frozen Owner/source/current0..2media/native/pins accepted noHTTP", lambda:None)

assert digest(W / "verify_public_result.py") == FRAMEWORK_SHA and digest(W / "capture_and_verify_public.py") == ADAPTER_SHA
assert digest(Path(__file__)) == TEST_START_SHA, "Offline helper changed during run"
receipt = {"schema":"ICV_MODELS_OFFLINE_ACTUAL_SOURCE_SYNTHETIC_TRANSPORT_REVIEW_V1", "status":"PASS_OFFLINE_ACTUAL_SOURCE_SYNTHETIC_PUBLICATION_ONLY", "at_utc":datetime.now(timezone.utc).isoformat(), "tests_passed":len(checks), "tests":checks, "framework_sha256":FRAMEWORK_SHA, "capture_adapter_sha256":ADAPTER_SHA, "test_helper_sha256":digest(Path(__file__)), "actual_sealed_fields_sha256":FIELDS_SHA, "source_disposition_sha256":digest(W / "root-final-source-disposition.json"), "baseline_sha256":digest(W / "preflight-public-catalogue.json"), "proposal_comparison":{"cards":len(expected), "fields_per_card":19, "exact_source_proposal_pins":sealed["proposal_sha256"], "root_common_template_deltas":proposal_deltas}, "actual_source_scope":{"source_groups":134, "CREATE_source_groups":88, "derived_cards":88, "HOLD_source_groups":46, "public_article_count":0}, "synthetic_owner_projection_sha256":owner_sha, "final_actual_inputs_bound":bool(args.require_actual_inputs), "actual_final_inputs":actual_inputs, "fixture_limits":"Actual88 sealed fields/source134 (88CREATE/46HOLD)/old3628baseline and21 original files; synthetic88 UUID/Owner/frozenledger/publicJSON responses. Actual reviewed paging/projections/WebP decoder run against mock bytes; synthetic transparent logo expectedbody and synthetic opaque solidPNG native are confined to deleted tempdirs, not real model assets or original witnesses. No actual final Owner/publication/NET claim in default mode. Optional --require-actual-inputs validates root real frozen0orN scope only after actual proofs exist.", "HTTP_requests":0, "production_mutations":False}
target = W / "verifier-offline-guards.json"
if target.exists():
    history = W / "guard-history"; history.mkdir(exist_ok=True)
    old = history / ("verifier-offline-guards-" + digest(target) + ".json")
    if not old.exists():
        old.write_bytes(target.read_bytes())
target.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"status":receipt["status"], "tests_passed":len(checks), "final_actual_inputs_bound":receipt["final_actual_inputs_bound"], "framework_sha256":FRAMEWORK_SHA, "capture_adapter_sha256":ADAPTER_SHA, "receipt_sha256":digest(target)}))
