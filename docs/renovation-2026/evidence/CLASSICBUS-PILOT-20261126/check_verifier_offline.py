#!/usr/bin/env python3
"""Offline guard fixtures only. Network is forbidden; production is never touched."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import uuid

WORK = Path(__file__).resolve().parent
SCRIPT = WORK / "verify_public_result.py"
spec = importlib.util.spec_from_file_location("classicbus_final_verifier", SCRIPT)
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)
def forbidden(*args, **kwargs):
    raise AssertionError("Offline fixture attempted network")
v.urlopen = forbidden
checks = []
def accepted(label, fn):
    fn()
    checks.append({"case": label, "status": "PASS", "expected": "ACCEPT"})
def rejected(label, fn):
    try:
        fn()
    except v.VerificationFailure:
        checks.append({"case": label, "status": "PASS", "expected": "REJECT"})
    else:
        raise AssertionError(label + ": invalid fixture accepted")

documents = {p.name: (json.loads(p.read_bytes()), hashlib.sha256(p.read_bytes()).hexdigest())
             for p in sorted(WORK.glob("publication-plan-batch-*.json"))}
actual_ledger = json.loads((WORK / "production-mutation-ledger.json").read_bytes())
adoption = json.loads((WORK / "root-final-scope-adoption.json").read_bytes())
logo_proof = json.loads((WORK / "logo-dimensions-independent-reproduction.json").read_bytes())
accepted("960x540 logo derived from exact native source and production processor, not API DTO",
         lambda: v.check_logo_expectation(logo_proof))
bad_logo=copy.deepcopy(logo_proof);bad_logo["independently_reproduced_logo_dimensions"]=[960,640]
rejected("incorrect forced3to2 logo canvas rejected",lambda:v.check_logo_expectation(bad_logo))
accepted("actual final four-batch root adoption", lambda: v.check_root_adoption(adoption, documents))
accepted("actual 67 published UUID ledger with exact sealed batch04 schema",
         lambda: v.approved_scope(actual_ledger, documents))
fixture = copy.deepcopy(actual_ledger)
fixture.update(state="ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION", publication_scope_sealed=True,
               publication_batches=[{"filename": n, "sha256": sha, "count": doc["count"]}
                                    for n, (doc, sha) in documents.items()])
rows = [(int(n[-7:-5]), row) for n, (doc, _) in documents.items() for row in doc["rows"]]
fixture["approved_item_count"] = len(rows)
fixture["new_items"] = [{"candidate_id": row["candidate_id"], "comparison_code_key": row["comparison_code_key_not_factory_article"],
                         "id": str(uuid.uuid5(uuid.NAMESPACE_URL, "offline-fixture:" + row["candidate_id"])),
                         "state": "published", "batch": batch} for batch, row in rows]
accepted("complete exact sealed scope fixture", lambda: v.approved_scope(fixture, documents))
def mutated_ledger(**updates):
    d=copy.deepcopy(fixture); d.update(updates); return d
rejected("scope not sealed", lambda: v.approved_scope(mutated_ledger(publication_scope_sealed=False), documents))
rejected("root still publishing", lambda: v.approved_scope(mutated_ledger(state="BATCH_01_34_PUBLISHED"), documents))
rejected("partial ledger missing last actual item", lambda: v.approved_scope(mutated_ledger(new_items=fixture["new_items"][:-1]), documents))
rejected("declared final count wrong", lambda: v.approved_scope(mutated_ledger(approved_item_count=len(rows)-1), documents))
d=copy.deepcopy(fixture);d["new_items"][-1]["state"]="draft"
rejected("last item still draft", lambda: v.approved_scope(d, documents))
d=copy.deepcopy(fixture);d["new_items"][-1]["id"]=d["new_items"][0]["id"]
rejected("duplicate actual item UUID", lambda: v.approved_scope(d, documents))
d=copy.deepcopy(fixture);d["new_items"][-1]["comparison_code_key"]="WRONG"
rejected("actual comparison key differs", lambda: v.approved_scope(d, documents))
d=copy.deepcopy(fixture);d["publication_batches"][0]["sha256"]="0"*64
rejected("edited sealed batch hash", lambda: v.approved_scope(d, documents))
d=copy.deepcopy(fixture);d["publication_batches"]=d["publication_batches"][:-1]
rejected("undeclared extra batch file", lambda: v.approved_scope(d, documents))
d=copy.deepcopy(fixture);d["publication_batches"].append(dict(d["publication_batches"][0]))
rejected("duplicate declared batch", lambda: v.approved_scope(d, documents))
d=copy.deepcopy(fixture);d["new_items"][0]["batch"]=99
rejected("actual candidate assigned to wrong batch", lambda: v.approved_scope(d, documents))
d=copy.deepcopy(fixture);d["generation_calls"]=1
rejected("unexpected generation", lambda: v.approved_scope(d, documents))
docs=copy.deepcopy(documents)
name=next(iter(docs));docs[name][0]["rows"][0]["catalogue_fields"]["article_number"]="FAKE_FACTORY_SKU"
rejected("unverified factory article asserted", lambda: v.approved_scope(fixture, docs))
docs=copy.deepcopy(documents)
docs["publication-plan-batch-04.json"][0]["rows"][-1]["proposed_action"]="UNREVIEWED_ACTION"
rejected("unknown special action rejected", lambda: v.approved_scope(fixture, docs))
docs=copy.deepcopy(documents)
doc,_=docs["publication-plan-batch-04.json"]
docs["publication-plan-batch-04.json"]=(doc,"f"*64)
d=copy.deepcopy(fixture);d["publication_batches"][-1]["sha256"]="f"*64
rejected("special action or absent media cannot use unapproved batch04 hash", lambda: v.approved_scope(d, docs))
d=copy.deepcopy(adoption);d["physical_article_null_row"]["candidate_id"]="WRONG_CANDIDATE"
rejected("root adoption cannot authorize another physical candidate", lambda: v.check_root_adoption(d, documents))
# Nested detail DTO count is zero in real API; only top-level count is authoritative.
accepted("actual maker DTO defaults zero with correct top-level count",
         lambda: v.check_maker_count({"manufacturer":{"item_count":0,"series_count":0},"item_count":len(rows),"series":[]}, len(rows)))
rejected("wrong authoritative top-level maker count",
         lambda: v.check_maker_count({"manufacturer":{"item_count":len(rows)},"item_count":len(rows)-1,"series":[]}, len(rows)))
base={"items":[{"id":"old","updated_at":"before","primary_image":{"media_id":"old-media"}}],
      "items_ru":[{"id":"old","updated_at":"before","primary_image":{"media_id":"old-media"}}]}
live={"old":copy.deepcopy(base["items"][0]),"new":{"id":"new"}}
accepted("old fields timestamps media exact with sole declared addition", lambda:v.old_preservation(base,live,{"new"},"en"))
d=copy.deepcopy(live);d["old"]["updated_at"]="after"
rejected("old item timestamp changed",lambda:v.old_preservation(base,d,{"new"},"en"))
d=copy.deepcopy(live);d["old"]["primary_image"]["media_id"]="changed-media"
rejected("old item primary media changed",lambda:v.old_preservation(base,d,{"new"},"en"))
d=copy.deepcopy(live);d["extra"]={"id":"extra"}
rejected("unapproved global item added",lambda:v.old_preservation(base,d,{"new"},"en"))
# Exact new-public field checks using a synthetic DTO shaped from one actual immutable row.
e=rows[0][1];f=e["catalogue_fields"];candidate=e["candidate_id"]
b=json.loads((WORK/"preflight-public-catalogue.json").read_bytes())
brands={r["id"]:r for r in b["brands"]}
item={"id":"fixture-id","manufacturer":{"id":v.CLASSICBUS},"name":f["display_name_ru"],
      **{k:f[k] for k in ("article_number","issue_number","prototype_model","prototype_production_years","colour_name","release_date")},
      "series":None,"merged_into_id":None,"merged_at":None,"aliases":f["aliases"],
      "brand":brands[f["brand_id"]] if f["brand_id"] else None,
      "scale":{"id":f["scale_id"],"denominator":43,"display_name":"1:43"},
      "primary_image":None,"created_at":"fixture-created","updated_at":"fixture-updated"}
accepted("exact localized new item with article null and no image",lambda:v.check_item(item,e,candidate,"fixture-id","ru",brands))
d=copy.deepcopy(item);d["primary_image"]={"media_id":"forbidden"}
rejected("new item unexpectedly illustrated",lambda:v.check_item(d,e,candidate,"fixture-id","ru",brands))
d=copy.deepcopy(item);d["name"]="Wrong title"
rejected("localized title differs",lambda:v.check_item(d,e,candidate,"fixture-id","ru",brands))
d=copy.deepcopy(item);d["scale"]["denominator"]=18
rejected("wrong scale",lambda:v.check_item(d,e,candidate,"fixture-id","ru",brands))
# Actual original ZIP and provided logo PNG bytes inspected locally only.
source=v.local_source_checks(actual_ledger)
checks.append({"case":"actual original archive and two identical own-logo PNGs unchanged","status":"PASS","expected":"READ_ONLY_LOCAL_HASH_AND_DECODE"})
receipt={"schema":"CLASSICBUS_VERIFIER_OFFLINE_GUARDS_V1","status":"PASS","at_utc":v.now(),
         "script_sha256":hashlib.sha256(SCRIPT.read_bytes()).hexdigest(),"checks":checks,"check_count":len(checks),
         "fixture_batch_counts":{n:doc["count"] for n,(doc,_) in documents.items()},
         "fixture_item_count":len(rows),"fixture_UUIDs_are_synthetic_not_production_claims":True,
         "network_calls":0,"production_mutations":False,"actual_local_source_preservation":source}
out=WORK/"verifier-offline-guard-checks.json"
out.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({"status":"PASS","checks":len(checks),"fixture_items":len(rows),"script_sha256":receipt["script_sha256"],
                  "receipt_sha256":hashlib.sha256(out.read_bytes()).hexdigest()}))
