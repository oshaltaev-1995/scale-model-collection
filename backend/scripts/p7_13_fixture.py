"""Synthetic-only P7.13 backup fixture and post-restore smoke."""

from __future__ import annotations

import asyncio
import hashlib
import os
import sys
import time
from datetime import UTC, datetime, timedelta
from io import BytesIO
from typing import Any, cast
from uuid import UUID

import boto3  # type: ignore[import-untyped]
import httpx
import psycopg
from botocore.client import Config  # type: ignore[import-untyped]
from PIL import Image
from sqlalchemy.engine import make_url

from scale_model_collection.config import Settings
from scale_model_collection.media_processing import process_image
from scale_model_collection.security import hash_password
from scale_model_collection.storage import S3ObjectStorage

USER = UUID("71300000-0000-4000-8000-000000000001")
COLLECTION = UUID("71300000-0000-4000-8000-000000000002")
ITEM = UUID("71300000-0000-4000-8000-000000000003")
MEDIA = UUID("71300000-0000-4000-8000-000000000004")
MANUFACTURER = UUID("71300000-0000-4000-8000-000000000005")
CATALOGUE_ITEM = UUID("71300000-0000-4000-8000-000000000006")
CATALOGUE_MEDIA = UUID("71300000-0000-4000-8000-000000000007")
PRIVATE_ORIGINAL = f"originals/{USER}/{MEDIA}/original"
CATALOGUE_ORIGINAL = f"catalogue-media/originals/{CATALOGUE_MEDIA}/original"


def _connection() -> psycopg.Connection[tuple[object, ...]]:
    parsed = make_url(os.environ["SMC_DATABASE_URL"])
    return psycopg.connect(
        host=parsed.host,
        port=parsed.port,
        dbname=parsed.database,
        user=parsed.username,
        password=parsed.password,
        autocommit=True,
    )


def _png(colour: tuple[int, int, int]) -> bytes:
    output = BytesIO()
    Image.new("RGB", (96, 64), colour).save(output, format="PNG")
    return output.getvalue()


def _client() -> Any:
    return boto3.client(
        "s3",
        endpoint_url=os.environ["SMC_S3_ENDPOINT_URL"],
        region_name=os.environ["SMC_S3_REGION"],
        aws_access_key_id=os.environ["SMC_S3_ACCESS_KEY"],
        aws_secret_access_key=os.environ["SMC_S3_SECRET_KEY"],
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def _one(cursor: Any) -> tuple[Any, ...]:
    row = cursor.fetchone()
    if row is None:
        raise AssertionError("required fixture row is missing")
    return cast(tuple[Any, ...], row)


def seed() -> None:
    private = _png((120, 40, 20))
    catalogue = _png((20, 80, 140))
    settings = Settings()
    password_hash = hash_password("p7-13 restore password", settings)
    private_processed = process_image(private, "image/png", settings)
    catalogue_processed = process_image(catalogue, "image/png", settings)
    s3 = _client()
    bucket = os.environ["SMC_S3_BUCKET"]
    expected_keys = [PRIVATE_ORIGINAL, CATALOGUE_ORIGINAL]
    s3.put_object(Bucket=bucket, Key=PRIVATE_ORIGINAL, Body=private, ContentType="image/png")
    s3.put_object(Bucket=bucket, Key=CATALOGUE_ORIGINAL, Body=catalogue, ContentType="image/png")
    now = datetime.now(UTC)
    with _connection() as connection:
        with connection.transaction():
            connection.execute("SET CONSTRAINTS ALL DEFERRED")
            connection.execute(
                "INSERT INTO users (id, default_collection_id, email, password_hash, "
                "email_verified_at, preferred_locale, preferred_currency, status, "
                "wishlist_visibility) VALUES (%s,%s,%s,%s,%s,'en','EUR','active','private')",
                (USER, COLLECTION, "p713-fixture@example.invalid", password_hash, now),
            )
            connection.execute(
                "INSERT INTO collections (id, owner_user_id, name, slug, is_default, visibility) "
                "VALUES (%s,%s,'P7.13 fixture','p7-13-fixture',true,'private')",
                (COLLECTION, USER),
            )
            connection.execute(
                "INSERT INTO collection_items (id, owner_user_id, collection_id, name, "
                "lifecycle_status, holding_role, visibility) "
                "VALUES (%s,%s,%s,'P7.13 private item','owned','collection','private')",
                (ITEM, USER, COLLECTION),
            )
            connection.execute(
                "INSERT INTO media (id, owner_user_id, collection_item_id, quarantine_storage_key, "
                "original_storage_key, original_filename, declared_media_type, detected_media_type, "
                "byte_size, width, height, processing_status, sort_order, is_primary, upload_expires_at) "
                "VALUES (%s,%s,%s,%s,%s,'private.png','image/png','image/png',%s,96,64,'ready',0,true,%s)",
                (
                    MEDIA,
                    USER,
                    ITEM,
                    f"quarantine/{USER}/{MEDIA}",
                    PRIVATE_ORIGINAL,
                    len(private),
                    now + timedelta(days=1),
                ),
            )
            for derivative in private_processed.derivatives:
                key = f"derivatives/{USER}/{MEDIA}/v1/{derivative.kind}.webp"
                expected_keys.append(key)
                s3.put_object(
                    Bucket=bucket, Key=key, Body=derivative.body, ContentType=derivative.media_type
                )
                connection.execute(
                    "INSERT INTO media_derivatives (id, media_id, kind, storage_key, media_type, "
                    "byte_size, width, height) VALUES (gen_random_uuid(),%s,%s,%s,%s,%s,%s,%s)",
                    (
                        MEDIA,
                        derivative.kind,
                        key,
                        derivative.media_type,
                        len(derivative.body),
                        derivative.width,
                        derivative.height,
                    ),
                )
            connection.execute(
                "INSERT INTO catalogue_manufacturers (id,name,normalized_name) "
                "VALUES (%s,'P7.13 Maker','p7 13 maker')",
                (MANUFACTURER,),
            )
            connection.execute(
                "INSERT INTO catalogue_items (id,manufacturer_id,name,normalized_name) "
                "VALUES (%s,%s,'P7.13 Catalogue Item','p7 13 catalogue item')",
                (CATALOGUE_ITEM, MANUFACTURER),
            )
            checksum = hashlib.sha256(catalogue).digest()
            connection.execute(
                "INSERT INTO catalogue_media (id,catalogue_item_id,original_target_catalogue_item_id,"
                "submitter_user_id,quarantine_storage_key,original_storage_key,original_filename,"
                "declared_media_type,detected_media_type,byte_size,width,height,processing_status,"
                "content_sha256,review_fingerprint,rights_basis,rights_declaration_version,"
                "rights_declared_at,rights_confirmed,attribution_required,content_kind,sort_order,"
                "is_primary,upload_expires_at) "
                "VALUES (%s,%s,%s,%s,%s,%s,'catalogue.png','image/png','image/png',%s,96,64,"
                "'approved',%s,%s,'own_work','p7.13-test',%s,true,false,'photograph',0,true,%s)",
                (
                    CATALOGUE_MEDIA,
                    CATALOGUE_ITEM,
                    CATALOGUE_ITEM,
                    USER,
                    f"catalogue-media/quarantine/{CATALOGUE_MEDIA}",
                    CATALOGUE_ORIGINAL,
                    len(catalogue),
                    checksum,
                    checksum,
                    now,
                    now + timedelta(days=1),
                ),
            )
            for derivative in catalogue_processed.derivatives:
                key = f"catalogue-media/derivatives/{CATALOGUE_MEDIA}/v1/{derivative.kind}.webp"
                expected_keys.append(key)
                s3.put_object(
                    Bucket=bucket, Key=key, Body=derivative.body, ContentType=derivative.media_type
                )
                connection.execute(
                    "INSERT INTO catalogue_media_derivatives (id,catalogue_media_id,kind,storage_key,"
                    "media_type,byte_size,width,height) VALUES (gen_random_uuid(),%s,%s,%s,%s,%s,%s,%s)",
                    (
                        CATALOGUE_MEDIA,
                        derivative.kind,
                        key,
                        derivative.media_type,
                        len(derivative.body),
                        derivative.width,
                        derivative.height,
                    ),
                )
    for key in expected_keys:
        for attempt in range(20):
            try:
                if s3.get_object(Bucket=bucket, Key=key)["Body"].read():
                    break
            except Exception:
                if attempt == 19:
                    raise
                time.sleep(0.25)
        else:
            raise AssertionError("source fixture object did not become readable")
    print("PASS representative source fixture", flush=True)


async def smoke() -> None:
    settings = Settings()
    storage = S3ObjectStorage(settings)
    with _connection() as connection:
        revision = _one(connection.execute("SELECT version_num FROM alembic_version"))[0]
        private_key = _one(
            connection.execute("SELECT original_storage_key FROM media WHERE id = %s", (MEDIA,))
        )[0]
        catalogue_key = _one(
            connection.execute(
                "SELECT original_storage_key FROM catalogue_media WHERE id = %s", (CATALOGUE_MEDIA,)
            )
        )[0]
        derivative_key = _one(
            connection.execute(
                "SELECT storage_key FROM media_derivatives WHERE media_id = %s AND kind = 'thumbnail'",
                (MEDIA,),
            )
        )[0]
    if revision != os.environ["SMC_EXPECTED_ALEMBIC_REVISION"]:
        raise AssertionError("restored schema revision mismatch")
    private = await storage.get(key=str(private_key))
    catalogue = await storage.get(key=str(catalogue_key))
    if not private or not catalogue:
        raise AssertionError("restored originals unavailable")
    api_url = os.environ["SMC_P713_API_URL"]
    origin = os.environ["SMC_PUBLIC_APP_URL"]
    async with httpx.AsyncClient(base_url=api_url, timeout=10) as client:
        csrf_response = await client.get("/api/v1/auth/csrf")
        csrf_response.raise_for_status()
        csrf = client.cookies.get("XSRF-TOKEN")
        if not csrf:
            raise AssertionError("restored API did not issue CSRF token")
        login = await client.post(
            "/api/v1/auth/login",
            headers={"Origin": origin, "X-XSRF-TOKEN": csrf},
            json={
                "email": "p713-fixture@example.invalid",
                "password": "p7-13 restore password",
            },
        )
        login.raise_for_status()
        collections = await client.get("/api/v1/collections")
        item = await client.get(f"/api/v1/items/{ITEM}")
        media = await client.get(f"/api/v1/items/{ITEM}/media")
        for response in (collections, item, media):
            response.raise_for_status()
        if len(collections.json()) != 1 or item.json()["id"] != str(ITEM):
            raise AssertionError("restored private collection/item API mismatch")
        grant_response = await client.get(f"/api/v1/media/{MEDIA}/read-grant?kind=thumbnail")
        grant_response.raise_for_status()
        gallery_response = await client.get(
            f"/api/v1/catalogue/media/items/{CATALOGUE_ITEM}/gallery"
        )
        gallery_response.raise_for_status()
        if len(gallery_response.json()["items"]) != 1:
            raise AssertionError("restored Catalogue media API mismatch")
    async with httpx.AsyncClient(timeout=10) as object_client:
        private_grant = await object_client.get(grant_response.json()["url"])
        catalogue_grant = await object_client.get(
            gallery_response.json()["items"][0]["derivative"]["url"]
        )
        private_grant.raise_for_status()
        catalogue_grant.raise_for_status()
        if private_grant.headers.get("content-type") != "image/webp":
            raise AssertionError("restored private media grant content type mismatch")
        if catalogue_grant.headers.get("content-type") != "image/webp":
            raise AssertionError("restored Catalogue media grant content type mismatch")
    regenerated = next(
        item
        for item in process_image(private, "image/png", settings).derivatives
        if item.kind == "thumbnail"
    )
    await storage.put(
        key=str(derivative_key), body=regenerated.body, content_type=regenerated.media_type
    )
    round_trip = await storage.get(key=str(derivative_key))
    if hashlib.sha256(round_trip).digest() != hashlib.sha256(regenerated.body).digest():
        raise AssertionError("representative derivative regeneration failed")
    print(
        "PASS restored authenticated collection/private/Catalogue media and regeneration",
        flush=True,
    )


def main() -> None:
    if sys.argv[1:] == ["seed"]:
        seed()
    elif sys.argv[1:] == ["smoke"]:
        asyncio.run(smoke())
    else:
        raise SystemExit("usage: p7_13_fixture.py seed|smoke")


if __name__ == "__main__":
    main()
