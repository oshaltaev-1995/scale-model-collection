"""The catalogue supplies a reference, never a photo for a private ZIP."""

import json
from io import BytesIO
from typing import cast
from zipfile import ZipFile

import pytest
from httpx import ASGITransport, AsyncClient
from tests.destructive_safety import isolated_database_url
from tests.integration.test_catalogue_media import (
    ORIGIN,
    _authenticate,
    _catalogue_media_context,
    _ready_manual_item_publication,
)
from tests.integration.test_import_export import MemoryStorage, _run_until
from tests.integration.test_private_media import _register_login, _upload_ready

from scale_model_collection.factory import create_app
from scale_model_collection.models import ExportJob
from scale_model_collection.storage import ObjectStorage


@pytest.mark.integration
@pytest.mark.parametrize("scope", ["collection", "all"])
async def test_catalogue_zip_contains_only_personal_photos(scope: str) -> None:
    async with _catalogue_media_context(isolated_database_url()) as context:
        admin, _, database, settings, storage = context
        headers, *_rest = await _authenticate(context)
        model, media, preview = await _ready_manual_item_publication(
            admin,
            database,
            settings,
            storage,
            headers,
            name="Catalogue RAF",
            colour="yellow",
            content_kind="prototype_illustration",
            prototype_granularity="exact_modification",
            rights={
                "rights_basis": "generated",
                "rights_confirmed": True,
                "evidence_note": "Owner prepared a generated illustration.",
            },
        )
        result = await admin.post(
            f"/api/v1/catalogue/review/illustrations/items/{model}/publication/publish",
            headers=headers,
            json={"expected_readiness_fingerprint": preview["readiness_fingerprint"]},
        )
        assert result.status_code == 200, result.text
        assert result.json()["public_projection_available"] is True
        art = [
            payload
            for key, payload in storage.objects.items()
            if key.startswith("catalogue-media/")
        ]
        assert len(art) >= 4
        export_storage = MemoryStorage()
        export_storage.objects = storage.objects
        app = create_app(
            settings=settings, database=database, storage=cast(ObjectStorage, export_storage)
        )
        async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as user:
            auth = await _register_login(user, database, settings, "ordinary-collector@example.com")
            detail = await user.get(f"/api/v1/catalogue/items/{model}")
            assert detail.json()["primary_image"] is not None
            collection = (await user.get("/api/v1/collections")).json()[0]["id"]
            added = await user.post(
                f"/api/v1/collections/{collection}/items",
                headers=auth,
                json={"name": "My RAF", "catalogue_item_id": str(model)},
            )
            assert added.status_code == 201, added.text
            item = added.json()["id"]
            payload = {"scope": scope}
            if scope == "collection":
                payload["collection_id"] = collection
            for with_photo in (False, True):
                wanted = {}
                if with_photo:
                    photo = await _upload_ready(
                        user, database, settings, storage, auth, item, "my-own.jpg"
                    )
                    (original,) = [
                        v
                        for k, v in storage.objects.items()
                        if k.startswith("originals/") and k.endswith(f"/{photo}/original")
                    ]
                    wanted[f"photos/{collection}/{item}/{photo}.jpg"] = original
                job = await user.post("/api/v1/exports", headers=auth, json=payload)
                assert job.status_code == 201, job.text
                job_id = job.json()["id"]
                assert (
                    await _run_until(
                        database, settings, export_storage, ExportJob, job_id, {"ready", "failed"}
                    )
                    == "ready"
                )
                (archive_bytes,) = [
                    v
                    for k, v in storage.objects.items()
                    if k.endswith(f"/{job_id}/collection-export.zip")
                ]
                with ZipFile(BytesIO(archive_bytes)) as archive:
                    names = {"data.json", "collection.xlsx", "manifest.json", *wanted}
                    assert sorted(archive.namelist()) == sorted(names)
                    for path, body in wanted.items():
                        assert archive.read(path) == body
                    manifest = json.loads(archive.read("manifest.json"))
                    assert {p["archive_path"] for p in manifest["photos"]} == wanted.keys()
                    tables = json.loads(archive.read("data.json"))["tables"]
                    assert tables["CatalogueReferences"][0]["id"] == str(model)
                    assert len(tables["Media"]) == len(wanted)
                    metadata = archive.read("manifest.json") + archive.read("data.json")
                    with ZipFile(BytesIO(archive.read("collection.xlsx"))) as workbook:
                        assert not any(n.startswith("xl/media/") for n in workbook.namelist())
                        metadata += b"".join(workbook.read(n) for n in workbook.namelist())
                    for forbidden in (
                        b"catalogue-media/",
                        b"storage.test",
                        b"original_storage_key",
                        str(media["id"]).encode(),
                        *art,
                    ):
                        assert forbidden not in metadata
