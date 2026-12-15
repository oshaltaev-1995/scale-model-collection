"""The media-only boundary cannot carry canonical/user rows or old image slots."""

import hashlib
from copy import deepcopy
from io import BytesIO
from uuid import uuid4

import pytest
from PIL import Image
from pydantic import ValidationError

from scale_model_collection.catalogue_media_append import (
    MEDIA_TABLE_ORDER,
    MediaAppendBundle,
    _source_assets,
    media_bundle_sha256,
)
from scale_model_collection.catalogue_selective_append import SelectiveAppendError


def payload():
    maker, item, media, selection, decision, pub = [str(uuid4()) for _ in range(6)]

    def image(kind, size):
        output = BytesIO()
        Image.new("RGB", size, "ivory").save(output, format=kind)
        return output.getvalue()

    original = image("PNG", (40, 30))
    rows = {name: [] for name in MEDIA_TABLE_ORDER}
    objects = []
    assets = {}

    def obj(key, body, mime):
        digest = hashlib.sha256(body).hexdigest()
        path = "objects/" + digest
        assets[path] = body
        objects.append(
            {
                "key": key,
                "sha256": digest,
                "byte_size": len(body),
                "content_type": mime,
                "asset_path": path,
            }
        )

    key = f"catalogue-media/originals/{media}/original"
    obj(key, original, "image/png")
    rows["catalogue_media"] = [
        {
            "id": media,
            "catalogue_item_id": item,
            "original_target_catalogue_item_id": item,
            "processing_status": "approved",
            "content_kind": "prototype_illustration",
            "prototype_granularity": "base_vehicle",
            "rights_basis": "generated",
            "is_primary": False,
            "original_storage_key": key,
            "detected_media_type": "image/png",
            "byte_size": len(original),
            "content_sha256": {"hex": hashlib.sha256(original).hexdigest()},
            "width": 40,
            "height": 30,
        }
    ]
    for kind in ["thumbnail", "gallery", "detail"]:
        body = image("WEBP", (20, 15))
        key = f"catalogue-media/derivatives/{media}/v1/{kind}.webp"
        obj(key, body, "image/webp")
        rows["catalogue_media_derivatives"].append(
            {
                "id": str(uuid4()),
                "catalogue_media_id": media,
                "kind": kind,
                "storage_key": key,
                "media_type": "image/webp",
                "byte_size": len(body),
                "width": 20,
                "height": 15,
            }
        )
    rows["catalogue_item_media_selections"] = [
        {"id": selection, "catalogue_item_id": item, "catalogue_media_id": media}
    ]
    rows["catalogue_item_media_decisions"] = [
        {
            "id": decision,
            "catalogue_item_id": item,
            "catalogue_media_id": media,
            "decision": "suitable",
        }
    ]
    rows["catalogue_media_item_publications"] = [
        {
            "id": pub,
            "catalogue_item_id": item,
            "catalogue_media_id": media,
            "selection_id": selection,
            "decision_id": decision,
            "event_type": "published",
            "event_number": 1,
        }
    ]
    return {
        "schema_version": "avd-media-append-v1",
        "source_revision": "20261213_0086",
        "target_revision": "20261213_0086",
        "manufacturer_id": maker,
        "expected_catalogue_item_count": 1,
        "expected_catalogue_sha256": "a" * 64,
        "root_review_sha256": "b" * 64,
        "items": [
            {
                "item_id": item,
                "sku": "1001KIT",
                "expected_lock_version": 1,
                "expected_item_facts_sha256": "c" * 64,
                "expected_item_row_sha256": "d" * 64,
            }
        ],
        "rows": rows,
        "objects": objects,
    }, assets


@pytest.mark.parametrize(
    "bad",
    [
        "canonical",
        "user",
        "actor",
        "item",
        "original_target",
        "duplicate",
        "factory",
        "missing_derivative",
        "object_key",
        "checksum",
        "source_key",
        "publication",
        "granularity",
        "preserved_target",
    ],
)
def test_invalid_scope_is_never_an_existing_data_edit(bad):
    data, _ = payload()
    row = data["rows"]["catalogue_media"][0]
    if bad == "canonical":
        data["rows"]["catalogue_items"] = [{"id": str(uuid4())}]
    elif bad == "user":
        data["rows"]["users"] = [{"id": str(uuid4())}]
    elif bad == "actor":
        row["submitter_user_id"] = str(uuid4())
    elif bad == "item":
        row["catalogue_item_id"] = str(uuid4())
    elif bad == "original_target":
        row["original_target_catalogue_item_id"] = str(uuid4())
    elif bad == "duplicate":
        row["duplicate_of_id"] = str(uuid4())
    elif bad == "factory":
        row["illustration_job_id"] = str(uuid4())
    elif bad == "missing_derivative":
        data["rows"]["catalogue_media_derivatives"].pop()
    elif bad == "object_key":
        row["original_storage_key"] = "catalogue-media/originals/old/original"
    elif bad == "checksum":
        row["content_sha256"] = {"hex": "0" * 64}
    elif bad == "source_key":
        data["objects"][0]["source_key"] = data["objects"][0]["key"]
    elif bad == "publication":
        data["rows"]["catalogue_media_item_publications"][0]["event_number"] = 2
    elif bad == "preserved_target":
        data["preserved_public_media"] = [
            {
                "item_id": data["items"][0]["item_id"],
                "media_id": str(uuid4()),
                "content_sha256": "0" * 64,
            }
        ]
    else:
        row["prototype_granularity"] = None
    with pytest.raises(ValidationError):
        MediaAppendBundle.model_validate(data)


def test_accepted_partial_subset_and_actual_raster_binding():
    data, assets = payload()
    bundle = MediaAppendBundle.model_validate(data)
    assert len(bundle.items) == 1 and len(media_bundle_sha256(bundle)) == 64
    _source_assets(bundle, assets)
    changed = deepcopy(data)
    changed["rows"]["catalogue_media"][0]["width"] = 41
    with pytest.raises(SelectiveAppendError, match="RASTER_METADATA"):
        _source_assets(MediaAppendBundle.model_validate(changed), assets)
    altered = dict(assets)
    altered[next(iter(altered))] = b"changed bytes"
    with pytest.raises(SelectiveAppendError, match="SOURCE_OBJECT_CHANGED"):
        _source_assets(bundle, altered)
