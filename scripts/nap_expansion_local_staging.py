"""Stage the reviewed NAP data through existing services in one disposable database.

This is a package-local acceptance runner, never a production importer. It refuses
every destination except this package's loopback PostgreSQL and HTTP endpoints.
The original 505 global rows are read-only comparison fixtures, without personal
data or storage keys. Catalogue creation/provenance uses the existing ingestion
review/apply service; RU/EN authoring uses the normal authenticated API.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import secrets
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from uuid import UUID

import httpx
from pydantic import SecretStr
from scale_model_collection.catalogue_domain import normalize_catalogue_name
from scale_model_collection.catalogue_ingestion import (
    CatalogueSourceRecordInput,
    SourceSnapshot,
    apply_catalogue_record,
    approve_catalogue_record,
    canonical_json_bytes,
    create_catalogue_source,
    process_ingestion_batch,
    request_ingestion_batch,
)
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueBrand,
    CatalogueItem,
    CatalogueItemSourceLink,
    CatalogueManufacturer,
    CatalogueScale,
    CatalogueSource,
    CatalogueSourceRecord,
    User,
)
from scale_model_collection.security import decrypt_job_payload
from sqlalchemy import func, select, text
from sqlalchemy.engine import make_url

MAKER = UUID("ce100109-0c0e-4379-aa5b-fc12c6130c21")
ORIGIN = "http://127.0.0.1:24303"
SOURCE_KEY = "nap.curated-expansion-20261118"


class ReviewedFileAdapter:
    """A sealed local file, with no network research or automatic decisions."""

    adapter_key = SOURCE_KEY
    parser_version = "reviewed-file-1"

    def __init__(self, records: list[dict[str, object]]) -> None:
        self.payload = canonical_json_bytes(records)

    async def fetch(self, _source: object) -> SourceSnapshot:
        return SourceSnapshot(
            observed_at=datetime.now(UTC),
            payload=self.payload,
            media_type="application/json",
            complete=True,
        )

    def parse(
        self, _source: object, snapshot: SourceSnapshot
    ) -> list[CatalogueSourceRecordInput]:
        return [
            CatalogueSourceRecordInput.model_validate(x)
            for x in json.loads(snapshot.payload)
        ]


def fixture_url() -> str:
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise ValueError("Only SMC_ENVIRONMENT=test is allowed")
    if any(os.environ.get(k) for k in ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE")):
        raise ValueError("Connection-profile overrides are forbidden")
    value = os.environ["SMC_DATABASE_URL"]
    url = make_url(value)
    if (
        url.drivername != "postgresql+psycopg"
        or url.host != "127.0.0.1"
        or url.port != 25436
        or url.database != "smc_nap_expansion_20261118_test"
        or url.username != "smc_test"
        or url.query
    ):
        raise ValueError("Destination is not the package-owned test database")
    return value


async def main(args: argparse.Namespace) -> None:
    url = fixture_url()  # Refuse before constructing an engine.
    baseline = json.loads(args.baseline.read_text())["rows"]
    ready = json.loads(args.ready.read_text())["rows"]
    ready = [r for r in ready if r["status"] == "NEW_READY"]
    if not ready or len(ready) > 57:
        raise ValueError("Expected a reviewed bounded selection")
    records = []
    for r in ready:
        records.append(
            {
                "source_record_key": r["gap_id"],
                "identity_kind": "opaque",
                "identity_stability": "stable",
                "external_key": r.get("candidate_code"),
                "source_url": r["sources"][0],
                "raw_payload": r,
                "facts": {
                    "manufacturer": "Наш Автопром",
                    "name": r["title_ru"],
                    "brand": r["brand"],
                    "scale": "1:43",
                    "article_number": r.get("article_number", r.get("candidate_code")),
                    "prototype_model": r["prototype"],
                    "colour_name": r["colour"],
                },
            }
        )
    adapter = ReviewedFileAdapter(records)
    digest = hashlib.sha256(adapter.payload).hexdigest()
    db = Database(url)
    try:
        async with db.sessions.begin() as s:
            if (
                await s.scalar(text("SELECT version_num FROM alembic_version"))
                != "20261117_0080"
            ):
                raise ValueError("Unexpected schema")
            if await s.get(CatalogueManufacturer, MAKER) is None:
                if await s.scalar(select(func.count()).select_from(CatalogueItem)):
                    raise ValueError("Refusing to seed over unrelated test data")
                s.add(
                    CatalogueManufacturer(
                        id=MAKER, name="Наш Автопром", normalized_name="наш автопром"
                    )
                )
                await s.flush()
                brands = {
                    r["brand_id"]: r["brand_name"] for r in baseline if r["brand_id"]
                }
                for key, name in brands.items():
                    s.add(
                        CatalogueBrand(
                            id=UUID(key),
                            name=name,
                            normalized_name=normalize_catalogue_name(name)[1],
                        )
                    )
                scale = baseline[0]["scale_id"]
                s.add(
                    CatalogueScale(id=UUID(scale), denominator=43, display_name="1:43")
                )
                await s.flush()
                for r in baseline:
                    s.add(
                        CatalogueItem(
                            id=UUID(r["id"]),
                            manufacturer_id=MAKER,
                            brand_id=UUID(r["brand_id"]) if r["brand_id"] else None,
                            scale_id=UUID(scale),
                            name=r["name"],
                            normalized_name=normalize_catalogue_name(r["name"])[1],
                            display_name_ru=r["display_name_ru"],
                            display_name_en=r["display_name_en"],
                            normalized_display_name_ru=normalize_catalogue_name(
                                r["display_name_ru"]
                            )[1]
                            if r["display_name_ru"]
                            else None,
                            article_number=r["article_number"],
                            editorial_state=r["editorial_state"],
                            lock_version=r["lock_version"],
                        )
                    )
            source = await s.scalar(
                select(CatalogueSource).where(CatalogueSource.source_key == SOURCE_KEY)
            )
            if source is None:
                source = await create_catalogue_source(
                    s,
                    source_key=SOURCE_KEY,
                    name="Reviewed NAP additions 2026-11-18",
                    source_type="structured_file",
                    adapter_key=adapter.adapter_key,
                    base_url=None,
                    locale="ru",
                )
            source_id = source.id
        async with db.sessions() as s:
            before = {
                str(i.id): (
                    i.name,
                    i.display_name_ru,
                    i.display_name_en,
                    i.article_number,
                    i.lock_version,
                    i.editorial_state,
                )
                for i in await s.scalars(
                    select(CatalogueItem).where(
                        CatalogueItem.id.in_([UUID(r["id"]) for r in baseline])
                    )
                )
            }
        async with db.sessions.begin() as s:
            batch, created = await request_ingestion_batch(
                s,
                source_id=source_id,
                request_key=f"nap-local:{digest}",
                parser_version=adapter.parser_version,
                operator_ref="nap-expansion-local-reviewed",
            )
            batch_id = batch.id
        await process_ingestion_batch(
            db.sessions, batch_id=batch_id, adapters={adapter.adapter_key: adapter}
        )
        async with db.sessions() as s:
            staged = list(
                await s.scalars(
                    select(CatalogueSourceRecord)
                    .where(CatalogueSourceRecord.batch_id == batch_id)
                    .order_by(CatalogueSourceRecord.source_record_key)
                )
            )
        applied = []
        for record in staged:
            if record.status == "unchanged":
                applied.append(
                    {
                        "record_id": str(record.id),
                        "gap_id": record.source_record_key,
                        "result": "unchanged",
                    }
                )
                continue
            if record.status != "applied":
                async with db.sessions.begin() as s:
                    if record.proposed_action == "update":
                        # One newly corroborated code, never an old-505 rewrite.
                        assert record.source_record_key == "GAP-043"
                        assert str(record.target_catalogue_item_id) not in before
                        await approve_catalogue_record(
                            s,
                            record_id=record.id,
                            action="update",
                            operator_ref="nap-expansion-local-reviewed",
                            target_catalogue_item_id=record.target_catalogue_item_id,
                            fields=("article_number",),
                        )
                    else:
                        await approve_catalogue_record(
                            s,
                            record_id=record.id,
                            action="create",
                            operator_ref="nap-expansion-local-reviewed",
                        )
            result = await apply_catalogue_record(
                db.sessions,
                record_id=record.id,
                expected_candidate_hash=record.candidate_sha256,
                operator_ref="nap-expansion-local-reviewed",
            )
            applied.append(
                {
                    "record_id": str(record.id),
                    "gap_id": record.source_record_key,
                    "result": result,
                }
            )

        # Ordinary authenticated authoring; no credentials or session tokens in the receipt.
        credentials = args.credentials
        if credentials.exists():
            login = json.loads(credentials.read_text())
        else:
            login = {
                "email": "nap-local-owner@example.com",
                "password": secrets.token_urlsafe(32),
            }
            credentials.write_text(json.dumps(login))
            credentials.chmod(0o600)
        async with httpx.AsyncClient(base_url=ORIGIN, timeout=30) as client:
            csrf = await client.get("/api/v1/auth/csrf")
            csrf.raise_for_status()
            headers = {
                "Origin": ORIGIN,
                "X-XSRF-TOKEN": client.cookies.get("XSRF-TOKEN", ""),
            }
            async with db.sessions() as s:
                exists = await s.scalar(
                    select(User.id).where(User.email == login["email"])
                )
            if exists is None:
                response = await client.post(
                    "/api/v1/auth/register",
                    headers=headers,
                    json={
                        **login,
                        "preferred_locale": "ru",
                        "preferred_currency": "RUB",
                        "terms_version": "2026-11-17",
                        "privacy_policy_version": "2026-11-17",
                        "accept_terms": True,
                        "acknowledge_privacy_policy": True,
                    },
                )
                if response.status_code != 202:
                    raise RuntimeError(
                        f"Synthetic registration failed: {response.status_code}"
                    )
                cfg = Settings(
                    environment=RuntimeEnvironment.TEST,
                    database_url=SecretStr(url),
                    email_payload_key=SecretStr(
                        "bG9jYWwtdGVzdC1vbmx5LTMyLWJ5dGUta2V5ISEhISE="
                    ),
                )
                async with db.sessions() as s:
                    job = await s.scalar(
                        select(BackgroundJob)
                        .where(BackgroundJob.kind == "send_verification_email")
                        .order_by(BackgroundJob.created_at.desc())
                    )
                    payload = decrypt_job_payload(
                        job.payload_encrypted, job_id=str(job.id), settings=cfg
                    )
                token = parse_qs(urlparse(str(payload["link"])).query)["token"][0]
                response = await client.post(
                    "/api/v1/auth/verify-email", headers=headers, json={"token": token}
                )
                response.raise_for_status()
                async with db.sessions.begin() as s:
                    owner = await s.scalar(
                        select(User).where(User.email == login["email"])
                    )
                    owner.is_owner_admin = True  # Synthetic fixture only.
            response = await client.post(
                "/api/v1/auth/login", headers=headers, json=login
            )
            response.raise_for_status()
            await client.get("/api/v1/auth/csrf")
            headers["X-XSRF-TOKEN"] = client.cookies.get("XSRF-TOKEN", "")
            output = []
            for r in ready:
                async with db.sessions() as s:
                    link = await s.scalar(
                        select(CatalogueItemSourceLink).where(
                            CatalogueItemSourceLink.source_id == source_id,
                            CatalogueItemSourceLink.source_record_key == r["gap_id"],
                        )
                    )
                    item_id = str(link.catalogue_item_id)
                path = f"/api/v1/catalogue/authoring/items/{item_id}"
                response = await client.get(path)
                response.raise_for_status()
                item = response.json()
                if (item["display_name_ru"], item["display_name_en"]) != (
                    r["title_ru"],
                    r["title_en"],
                ):
                    response = await client.patch(
                        path,
                        headers=headers,
                        json={
                            "expected_lock_version": item["lock_version"],
                            "display_name_ru": r["title_ru"],
                            "display_name_en": r["title_en"],
                        },
                    )
                    response.raise_for_status()
                localized = {}
                for locale in ("ru", "en"):
                    response = await client.get(
                        f"/api/v1/catalogue/items/{item_id}",
                        headers={"X-OMA-Locale": locale},
                    )
                    response.raise_for_status()
                    localized[locale] = response.json()
                    assert localized[locale]["name"] == r[f"title_{locale}"]
                output.append(
                    {
                        **r,
                        "catalogue_item_id": item_id,
                        "source_link": str(link.id),
                        "local_url": f"{ORIGIN}/ru/catalogue/items/{item_id}",
                        "public_projection_ru": localized["ru"],
                        "public_projection_en": localized["en"],
                    }
                )
        async with db.sessions() as s:
            after = {
                str(i.id): (
                    i.name,
                    i.display_name_ru,
                    i.display_name_en,
                    i.article_number,
                    i.lock_version,
                    i.editorial_state,
                )
                for i in await s.scalars(
                    select(CatalogueItem).where(
                        CatalogueItem.id.in_([UUID(r["id"]) for r in baseline])
                    )
                )
            }
            assert before == after and len(after) == 506
            total = await s.scalar(
                select(func.count())
                .select_from(CatalogueItem)
                .where(
                    CatalogueItem.manufacturer_id == MAKER,
                    CatalogueItem.editorial_state == "published",
                )
            )
        args.output.write_text(
            json.dumps(
                {
                    "schema": "20261117_0080",
                    "manifest_sha256": digest,
                    "source_id": str(source_id),
                    "batch_id": str(batch_id),
                    "batch_created": created,
                    "baseline_rows_unchanged": len(after),
                    "published_count_local": total,
                    "production_writes": 0,
                    "operations": applied,
                    "rows": output,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        )
        print(
            json.dumps(
                {
                    "new_cards": len(output),
                    "baseline_rows_unchanged": len(after),
                    "local_total_published": total,
                    "production_writes": 0,
                    "batch_created": created,
                }
            )
        )
    finally:
        await db.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("baseline", "ready", "output", "credentials"):
        parser.add_argument(f"--{key}", required=True, type=Path)
    asyncio.run(main(parser.parse_args()))
