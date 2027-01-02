"""Selective append rejects foreign scope, lossy projection and object overwrites."""

import hashlib
from copy import deepcopy
from io import BytesIO
from uuid import uuid4

import pytest
from PIL import Image
from pydantic import ValidationError
from sqlalchemy import Column, MetaData, String, Table
from sqlalchemy.dialects.postgresql import UUID as PGUUID

from scale_model_collection.catalogue_ingestion import (
    CatalogueSourceRecordInput,
    normalize_source_record,
    sha256_json,
)
from scale_model_collection.catalogue_selective_append import (
    ConditionalS3AppendStorage,
    SelectiveAppendBundle,
    SelectiveAppendError,
    bundle_sha256,
    project_row,
    verify_or_append_objects,
)
from scale_model_collection.storage import StorageNotFound, StorageVersionMismatch


def bundle_payload():
    maker, item, source, batch, record, scale = [str(uuid4()) for _ in range(6)]
    source_input = CatalogueSourceRecordInput.model_validate(
        {
            "source_record_key": "AVD-R-1001KIT",
            "identity_kind": "opaque",
            "identity_stability": "stable",
            "external_key": "1001KIT",
            "source_url": "https://example.test/avd/1001KIT",
            "raw_payload": {"source": "reviewed fixture"},
            "facts": {
                "manufacturer": "AVD Models",
                "name": "Test kit",
                "scale": "1:43",
                "article_number": "1001KIT",
            },
        }
    )
    candidate, issues = normalize_source_record(source_input)
    assert candidate is not None and not issues
    facts = candidate.model_dump(mode="json")
    digest = {"hex": sha256_json(facts).hex()}
    return {
        "schema_version": "avd-selective-append-v1",
        "source_revision": "20261213_0086",
        "target_revision": "20261213_0086",
        "root_review_sha256": "a" * 64,
        "manufacturer_id": maker,
        "sku_to_item_id": {"1001KIT": item},
        "rows": {
            "catalogue_manufacturers": [
                {"id": maker, "name": "AVD Models", "normalized_name": "avd models"}
            ],
            "catalogue_items": [
                {
                    "id": item,
                    "manufacturer_id": maker,
                    "name": "Test kit",
                    "normalized_name": "test kit",
                    "article_number": "1001KIT",
                    "scale_id": scale,
                }
            ],
            "catalogue_sources": [
                {
                    "id": source,
                    "source_key": "avd.reviewed.fixture",
                    "name": "Reviewed AVD fixture",
                    "source_type": "structured_file",
                    "adapter_key": "frozen.avd",
                    "enabled": True,
                }
            ],
            "catalogue_ingestion_batches": [
                {
                    "id": batch,
                    "source_id": source,
                    "request_key": "fixture-" + batch,
                    "parser_version": "1",
                    "status": "closed",
                }
            ],
            "catalogue_source_records": [
                {
                    "id": record,
                    "batch_id": batch,
                    "source_id": source,
                    "source_record_key": "AVD-R-1001KIT",
                    "identity_kind": "opaque",
                    "identity_stability": "stable",
                    "external_key": "1001KIT",
                    "raw_payload_json": {},
                    "raw_record_sha256": {"hex": "b" * 64},
                    "candidate_json": facts,
                    "candidate_sha256": digest,
                    "reviewed_candidate_sha256": digest,
                    "status": "applied",
                    "proposed_action": "create",
                    "target_catalogue_item_id": item,
                    "reviewed_at": "2026-12-14T12:00:00+00:00",
                    "applied_at": "2026-12-14T12:00:00+00:00",
                    "issues_json": [],
                    "review_metadata_json": {"operator_ref": "reviewed-source-owner"},
                    "applied_change_json": {},
                }
            ],
        },
        "references": [
            {
                "table": "catalogue_scales",
                "values": {"id": scale, "denominator": 43, "display_name": "1:43"},
            }
        ],
        "objects": [],
    }


def with_logo(payload):
    value = deepcopy(payload)
    logo, operation = str(uuid4()), str(uuid4())

    def raster(kind):
        out = BytesIO()
        Image.new("RGB", (40, 30), "ivory").save(out, format=kind)
        return out.getvalue()

    original, display = raster("PNG"), raster("WEBP")
    original_key = f"catalogue-logos/{logo}/original.png"
    display_key = f"catalogue-logos/{logo}/display.webp"
    value["rows"]["catalogue_logos"] = [
        {
            "id": logo,
            "target_kind": "manufacturer",
            "target_key": value["manufacturer_id"],
            "locale_scope": "default",
            "status": "active",
            "original_storage_key": original_key,
            "display_storage_key": display_key,
            "content_sha256": {"hex": hashlib.sha256(original).hexdigest()},
            "byte_size": len(original),
            "detected_media_type": "image/png",
            "original_filename": "owned-logo.png",
            "rights_basis": "own_work",
            "author": "OMA VERSTAS",
            "usage_context": "Reviewed manufacturer identity logo",
            "legal_note": "Owner supplied and approved original logo asset.",
            "uploaded_by_user_id": None,
            "disabled_by_user_id": None,
        }
    ]
    value["objects"] = [
        {
            "key": key,
            "source_key": f"catalogue-logos/operations/{operation}/" + key.rsplit("/", 1)[-1],
            "sha256": hashlib.sha256(body).hexdigest(),
            "byte_size": len(body),
            "content_type": kind,
            "asset_path": path,
        }
        for key, body, kind, path in [
            (original_key, original, "image/png", "objects/original.png"),
            (display_key, display, "image/webp", "objects/display.webp"),
        ]
    ]
    return value, {"objects/original.png": original, "objects/display.webp": display}


@pytest.mark.parametrize(
    "bad",
    [
        "private_table",
        "other_maker",
        "foreign_item",
        "actor",
        "missing_provenance",
        "extra_object",
        "locale_logo",
        "duplicate_sku",
    ],
)
def test_scope_and_private_actor_fail_closed(bad):
    value = bundle_payload()
    if bad == "private_table":
        value["rows"]["users"] = [{"id": str(uuid4())}]
    elif bad == "other_maker":
        value["rows"]["catalogue_items"][0]["manufacturer_id"] = str(uuid4())
    elif bad == "foreign_item":
        value["rows"]["catalogue_source_records"][0]["target_catalogue_item_id"] = str(uuid4())
    elif bad == "actor":
        value, _ = with_logo(value)
        value["rows"]["catalogue_logos"][0]["uploaded_by_user_id"] = str(uuid4())
    elif bad == "missing_provenance":
        value["rows"]["catalogue_source_records"] = []
    elif bad == "extra_object":
        value["objects"] = [
            {
                "key": "catalogue-media/private",
                "sha256": "a" * 64,
                "byte_size": 1,
                "content_type": "image/png",
                "asset_path": "a.png",
            }
        ]
    elif bad == "locale_logo":
        value, _ = with_logo(value)
        value["rows"]["catalogue_logos"][0]["locale_scope"] = "en"
    else:
        value["sku_to_item_id"]["1001kit"] = str(uuid4())
    with pytest.raises(ValidationError):
        SelectiveAppendBundle.model_validate(value)


@pytest.mark.parametrize("field", ["source_revision", "target_revision"])
def test_append_accepts_only_reviewed_schema_revisions(field: str) -> None:
    value = bundle_payload()
    for revision in (
        "20261213_0086",
        "20261221_0087",
        "20261222_0088",
        "20261223_0089",
        "20261230_0099",
        "20261230_0100",
        "20270102_0101",
    ):
        value[field] = revision
        assert getattr(SelectiveAppendBundle.model_validate(value), field) == revision
    for revision in ("20261230_0098", "head"):
        value[field] = revision
        with pytest.raises(ValidationError):
            SelectiveAppendBundle.model_validate(value)


def test_exact_full_sku_and_known_default_projection_only():
    value = bundle_payload()
    model = SelectiveAppendBundle.model_validate(value)
    assert len(bundle_sha256(model)) == 64 and model.sku_to_item_id["1001KIT"]
    table = Table(
        "catalogue_logos",
        MetaData(),
        Column("id", PGUUID(as_uuid=True), primary_key=True),
        Column("status", String, nullable=False),
    )
    identifier = str(uuid4())
    projected = project_row(
        table, {"id": identifier, "status": "active", "locale_scope": "default"}
    )
    assert str(projected["id"]) == identifier and "locale_scope" not in projected
    for unsupported in (
        {"locale_scope": "en"},
        {"locale_scope": "default", "unknown_future_field": None},
    ):
        with pytest.raises(SelectiveAppendError, match="UNSUPPORTED_SOURCE_FIELD"):
            project_row(table, {"id": identifier, "status": "active", **unsupported})
    with pytest.raises(SelectiveAppendError, match="REQUIRED_TARGET_FIELD_MISSING"):
        project_row(table, {"id": identifier})


class AppendMemory:
    atomic_append_verified = True

    def __init__(self):
        self.objects = {}
        self.puts = []
        self.race = False

    async def get(self, *, key):
        if key not in self.objects:
            raise StorageNotFound("missing")
        return self.objects[key]

    async def put_if_absent(self, *, key, body, content_type):
        if self.race:
            self.objects[key] = b"concurrent unrelated bytes"
            raise StorageVersionMismatch("already exists")
        if key in self.objects:
            raise StorageVersionMismatch("already exists")
        self.objects[key] = body
        self.puts.append(key)


@pytest.mark.asyncio
async def test_objects_are_append_only_and_retry_needs_matching_committed_receipt():
    value, assets = with_logo(bundle_payload())
    bundle = SelectiveAppendBundle.model_validate(value)
    storage = AppendMemory()
    receipt = await verify_or_append_objects(
        storage, bundle, assets, install=True, matching_committed_receipt=False
    )
    assert receipt.package_sha256 == bundle_sha256(bundle) and len(storage.puts) == 2
    before = dict(storage.objects)
    with pytest.raises(SelectiveAppendError, match="WITHOUT_RECEIPT"):
        await verify_or_append_objects(
            storage, bundle, assets, install=True, matching_committed_receipt=False
        )
    await verify_or_append_objects(
        storage, bundle, assets, install=False, matching_committed_receipt=True
    )
    assert storage.objects == before and len(storage.puts) == 2
    key = next(iter(storage.objects))
    storage.objects[key] = b"unrelated protected object"
    with pytest.raises(SelectiveAppendError, match="EXISTING_OBJECT_CONFLICT"):
        await verify_or_append_objects(
            storage, bundle, assets, install=True, matching_committed_receipt=True
        )
    assert storage.objects[key] == b"unrelated protected object"


@pytest.mark.asyncio
async def test_object_race_and_changed_source_fail_without_overwrite():
    value, assets = with_logo(bundle_payload())
    bundle = SelectiveAppendBundle.model_validate(value)
    storage = AppendMemory()
    storage.race = True
    with pytest.raises(SelectiveAppendError, match="CONCURRENT_CREATE"):
        await verify_or_append_objects(
            storage, bundle, assets, install=True, matching_committed_receipt=False
        )
    assert all(body == b"concurrent unrelated bytes" for body in storage.objects.values())
    storage = AppendMemory()
    assets[next(iter(assets))] = b"changed input"
    with pytest.raises(SelectiveAppendError, match="SOURCE_OBJECT_CHANGED"):
        await verify_or_append_objects(
            storage, bundle, assets, install=True, matching_committed_receipt=False
        )
    assert not storage.objects


@pytest.mark.asyncio
async def test_s3_adapter_sends_atomic_create_precondition(monkeypatch):
    storage = object.__new__(ConditionalS3AppendStorage)
    storage._bucket = "isolated-test"
    storage.atomic_append_verified = True
    calls = []

    async def call(method, **kwargs):
        calls.append((method, kwargs))

    monkeypatch.setattr(storage, "_call", call)
    await storage.put_if_absent(key="new/key", body=b"new", content_type="image/png")
    assert calls == [
        (
            "put_object",
            {
                "Bucket": "isolated-test",
                "Key": "new/key",
                "Body": b"new",
                "ContentType": "image/png",
                "IfNoneMatch": "*",
            },
        )
    ]


@pytest.mark.parametrize("ignores_condition", [False, True])
async def test_actual_capability_probe_is_required_and_rejects_lying_s3(ignores_condition):
    class ProbeStorage(ConditionalS3AppendStorage):
        def __init__(self):
            self.objects = {}

        async def get(self, *, key):
            if key not in self.objects:
                raise StorageNotFound("missing")
            return self.objects[key]

        async def _put_conditional(self, *, key, body, content_type):
            if key in self.objects and not ignores_condition:
                raise StorageVersionMismatch("precondition")
            self.objects[key] = body

        async def delete(self, *, key):
            del self.objects[key]

    storage = ProbeStorage()
    with pytest.raises(SelectiveAppendError, match="NOT_VERIFIED"):
        await storage.put_if_absent(key="real/object", body=b"new", content_type="image/png")
    if ignores_condition:
        with pytest.raises(SelectiveAppendError, match="UNSUPPORTED"):
            await storage.verify_atomic_append_capability()
        assert not storage.atomic_append_verified
    else:
        await storage.verify_atomic_append_capability()
        assert storage.atomic_append_verified
    assert storage.objects == {}  # Only the fresh owned probe key was touched and removed.


@pytest.mark.parametrize(
    "private_value",
    ["/Users/private/source.png", "owner@example.test", "https://s3.test/a?X-Amz-Signature=secret"],
)
def test_private_or_signed_source_text_is_not_portable(private_value):
    payload = bundle_payload()
    payload["rows"]["catalogue_source_records"][0]["raw_payload_json"]["note"] = private_value
    with pytest.raises(ValidationError):
        SelectiveAppendBundle.model_validate(payload)


@pytest.mark.parametrize(
    "bad",
    [
        "missing_author",
        "external_without_evidence",
        "blank_context",
        "unreserved_operation_namespace",
    ],
)
def test_logo_revalidates_current_rights_and_reserved_namespace(bad):
    payload, _ = with_logo(bundle_payload())
    logo = payload["rows"]["catalogue_logos"][0]
    if bad == "missing_author":
        logo["author"] = None
    elif bad == "external_without_evidence":
        logo["rights_basis"] = "licensed"
    elif bad == "blank_context":
        logo["legal_note"] = " " * 20
    else:
        logo["display_storage_key"] = f"catalogue-logos/operations/{uuid4()}/display.webp"
    with pytest.raises(ValidationError):
        SelectiveAppendBundle.model_validate(payload)


def test_brand_reference_requires_semantics_not_just_existing_uuid():
    payload = bundle_payload()
    brand = str(uuid4())
    payload["rows"]["catalogue_items"][0]["brand_id"] = brand
    payload["references"].append({"table": "catalogue_brands", "values": {"id": brand}})
    with pytest.raises(ValidationError, match="semantic snapshot"):
        SelectiveAppendBundle.model_validate(payload)
