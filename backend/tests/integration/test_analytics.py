"""Canonical Phase 7 analytics correctness and tenant-isolation tests."""

import os
from collections.abc import AsyncIterator
from copy import deepcopy
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import cast
from urllib.parse import parse_qs, urlparse
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import event, select, text
from tests.destructive_safety import isolated_database_url
from tests.synthetic_collection import seed_synthetic_collection

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    Acquisition,
    BackgroundJob,
    CatalogueItem,
    CatalogueManufacturer,
    Collection,
    CollectionCategory,
    CollectionItem,
    CustomEvent,
    Disposition,
    Media,
    User,
    Valuation,
    WishlistItem,
)
from scale_model_collection.security import decrypt_job_payload

ORIGIN = "http://testserver"


def _database_url() -> str:
    return isolated_database_url()


@pytest.fixture
async def analytics_context() -> AsyncIterator[tuple[FastAPI, Database, Settings]]:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(_database_url()),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
    )
    database = Database(_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE auth_rate_limits, audit_events, background_jobs, "
                "password_reset_tokens, email_verification_tokens, sessions, users "
                "RESTART IDENTITY CASCADE"
            )
        )
    app = create_app(settings=settings, database=database)
    yield app, database, settings
    await database.dispose()


async def _headers(client: AsyncClient) -> dict[str, str]:
    assert (await client.get("/api/v1/auth/csrf")).status_code == 200
    csrf = client.cookies.get("XSRF-TOKEN")
    assert csrf is not None
    return {
        "Origin": ORIGIN,
        "X-XSRF-TOKEN": csrf,
        "Content-Type": "application/json",
    }


async def _register_verify_login(
    client: AsyncClient, database: Database, settings: Settings, *, email: str
) -> None:
    headers = await _headers(client)
    response = await client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "email": email,
            "password": "a secure password for phase seven",
            "preferred_locale": "en",
            "preferred_currency": "EUR",
            "terms_version": "2026-10-17",
            "accept_terms": True,
            "privacy_policy_version": "2026-11-10",
            "acknowledge_privacy_policy": True,
        },
    )
    assert response.status_code == 202
    async with database.sessions() as session:
        job = (
            (
                await session.execute(
                    select(BackgroundJob)
                    .where(BackgroundJob.kind == "send_verification_email")
                    .order_by(BackgroundJob.created_at.desc(), BackgroundJob.id.desc())
                )
            )
            .scalars()
            .first()
        )
        assert job is not None and job.payload_encrypted is not None
        payload = decrypt_job_payload(job.payload_encrypted, job_id=str(job.id), settings=settings)
    token = parse_qs(urlparse(str(payload["link"])).query)["token"][0]
    assert (
        await client.post("/api/v1/auth/verify-email", headers=headers, json={"token": token})
    ).status_code == 200
    assert (
        await client.post(
            "/api/v1/auth/login",
            headers=headers,
            json={"email": email, "password": "a secure password for phase seven"},
        )
    ).status_code == 200


async def _seed_canonical_analytics(database: Database, owner_email: str) -> tuple[str, str]:
    now = datetime.now(UTC)
    async with database.sessions() as session, session.begin():
        owner = await session.scalar(select(User).where(User.email == owner_email))
        assert owner is not None
        first = await session.scalar(
            select(Collection).where(
                Collection.id == owner.default_collection_id,
                Collection.owner_user_id == owner.id,
            )
        )
        assert first is not None
        first.name = "Road models"
        second = Collection(
            owner_user_id=owner.id,
            name="Rail models",
            slug="rail-models",
            is_default=False,
        )
        session.add(second)
        await session.flush()
        rare_first = CollectionCategory(
            collection_id=first.id, owner_user_id=owner.id, name="Rare", sort_order=0
        )
        rare_second = CollectionCategory(
            collection_id=second.id, owner_user_id=owner.id, name="Rare", sort_order=0
        )
        session.add_all([rare_first, rare_second])
        await session.flush()

        curated = CollectionItem(
            owner_user_id=owner.id,
            collection_id=first.id,
            name="Long canonical curated model",
            lifecycle_status="owned",
            holding_role="collection",
            model_manufacturer="Maker",
            scale="1:43",
            vehicle_type="car",
            condition="excellent",
            category_id=rare_first.id,
        )
        duplicate = CollectionItem(
            owner_user_id=owner.id,
            collection_id=first.id,
            name="Similar physical duplicate",
            lifecycle_status="owned",
            holding_role="duplicate",
            model_manufacturer="maker",
            scale="1:43",
        )
        sold_archived = CollectionItem(
            owner_user_id=owner.id,
            collection_id=first.id,
            name="Sold and archived",
            lifecycle_status="sold",
            holding_role="collection",
            archived_at=now,
        )
        exchanged = CollectionItem(
            owner_user_id=owner.id,
            collection_id=first.id,
            name="Exchanged",
            lifecycle_status="exchanged",
            holding_role="duplicate",
        )
        gifted = CollectionItem(
            owner_user_id=owner.id,
            collection_id=first.id,
            name="Gifted",
            lifecycle_status="gifted",
            holding_role="collection",
        )
        lost = CollectionItem(
            owner_user_id=owner.id,
            collection_id=first.id,
            name="Lost",
            lifecycle_status="lost",
            holding_role="collection",
        )
        second_curated = CollectionItem(
            owner_user_id=owner.id,
            collection_id=second.id,
            name="Second collection item",
            lifecycle_status="owned",
            holding_role="collection",
            model_manufacturer="Maker",
            scale="H0",
            vehicle_type="railway",
            category_id=rare_second.id,
        )
        deleted = CollectionItem(
            owner_user_id=owner.id,
            collection_id=first.id,
            name="Recovery-window item",
            lifecycle_status="sold",
            holding_role="collection",
            archived_at=now,
            deleted_at=now,
            purge_after=now + timedelta(days=30),
        )
        session.add_all(
            [curated, duplicate, sold_archived, exchanged, gifted, lost, second_curated, deleted]
        )
        await session.flush()

        session.add_all(
            [
                Acquisition(
                    collection_item_id=curated.id,
                    owner_user_id=owner.id,
                    acquisition_type="purchase",
                    date_start=date(2024, 5, 10),
                    date_precision="exact_day",
                    date_display_text="2024-05-10",
                    seller_name="eBay",
                    source="Online",
                    price=Decimal("100.0000"),
                    currency="RUB",
                ),
                Acquisition(
                    collection_item_id=duplicate.id,
                    owner_user_id=owner.id,
                    acquisition_type="purchase",
                    date_start=date(2023, 1, 1),
                    date_end=date(2023, 12, 31),
                    date_precision="year",
                    date_display_text="2023",
                    seller_name="ebay",
                    source="Online",
                    price=Decimal("50.0000"),
                    currency="EUR",
                ),
                Acquisition(
                    collection_item_id=second_curated.id,
                    owner_user_id=owner.id,
                    acquisition_type="purchase",
                    date_start=date(2022, 1, 1),
                    date_end=date(2022, 12, 31),
                    date_precision="approximate",
                    date_display_text="about 2022",
                    seller_name="Collector fair",
                    source="Offline",
                    price=Decimal("25.0000"),
                    currency="RUB",
                ),
                Acquisition(
                    collection_item_id=sold_archived.id,
                    owner_user_id=owner.id,
                    acquisition_type="gift",
                    date_precision="unknown",
                    date_display_text="unknown",
                ),
            ]
        )
        session.add_all(
            [
                Disposition(
                    collection_item_id=sold_archived.id,
                    owner_user_id=owner.id,
                    kind="sale",
                    occurred_start=date(2024, 7, 1),
                    occurred_precision="exact_day",
                    occurred_display_text="2024-07-01",
                    amount=Decimal("80.0000"),
                    currency="RUB",
                    prior_holding_role="collection",
                ),
                Disposition(
                    collection_item_id=exchanged.id,
                    owner_user_id=owner.id,
                    kind="exchange",
                    occurred_start=date(2024, 1, 1),
                    occurred_end=date(2024, 12, 31),
                    occurred_precision="year",
                    occurred_display_text="2024",
                    prior_holding_role="duplicate",
                ),
                Disposition(
                    collection_item_id=gifted.id,
                    owner_user_id=owner.id,
                    kind="gift",
                    occurred_start=date(2020, 1, 1),
                    occurred_end=date(2021, 12, 31),
                    occurred_precision="range",
                    occurred_display_text="2020–2021",
                    prior_holding_role="collection",
                ),
                Disposition(
                    collection_item_id=lost.id,
                    owner_user_id=owner.id,
                    kind="lost",
                    occurred_precision="unknown",
                    occurred_display_text="unknown",
                    prior_holding_role="collection",
                ),
            ]
        )
        old = Valuation(
            collection_item_id=curated.id,
            owner_user_id=owner.id,
            valued_start=date(2023, 1, 1),
            valued_precision="exact_day",
            valued_display_text="2023-01-01",
            amount=Decimal("100.0000"),
            currency="RUB",
        )
        session.add(old)
        await session.flush()
        session.add_all(
            [
                Valuation(
                    collection_item_id=curated.id,
                    owner_user_id=owner.id,
                    valued_start=date(2024, 6, 1),
                    valued_precision="exact_day",
                    valued_display_text="2024-06-01",
                    amount=Decimal("120.0000"),
                    currency="RUB",
                    supersedes_valuation_id=old.id,
                ),
                Valuation(
                    collection_item_id=curated.id,
                    owner_user_id=owner.id,
                    valued_precision="unknown",
                    valued_display_text="unknown",
                    amount=Decimal("20.0000"),
                    currency="EUR",
                ),
                Valuation(
                    collection_item_id=duplicate.id,
                    owner_user_id=owner.id,
                    valued_start=date(2024, 3, 1),
                    valued_end=date(2024, 3, 31),
                    valued_precision="month",
                    valued_display_text="2024-03",
                    amount=Decimal("50.0000"),
                    currency="RUB",
                ),
                Valuation(
                    collection_item_id=second_curated.id,
                    owner_user_id=owner.id,
                    valued_start=date(2024, 1, 1),
                    valued_end=date(2024, 12, 31),
                    valued_precision="year",
                    valued_display_text="2024",
                    amount=Decimal("30.0000"),
                    currency="EUR",
                ),
                Valuation(
                    collection_item_id=sold_archived.id,
                    owner_user_id=owner.id,
                    valued_start=date(2024, 1, 1),
                    valued_precision="exact_day",
                    valued_display_text="2024-01-01",
                    amount=Decimal("999.0000"),
                    currency="RUB",
                ),
            ]
        )
        session.add_all(
            [
                WishlistItem(
                    user_id=owner.id,
                    name="High priority target",
                    priority="high",
                    target_collection_id=first.id,
                ),
                WishlistItem(
                    user_id=owner.id,
                    name="Dismissed target",
                    priority="normal",
                    dismissed_at=now,
                ),
                WishlistItem(
                    user_id=owner.id,
                    name="Fulfilled target",
                    priority="normal",
                    fulfilled_at=now,
                    fulfilled_collection_item_id=second_curated.id,
                    target_collection_id=second.id,
                ),
            ]
        )
        return str(first.id), str(second.id)


async def _seed_completion_metrics(
    database: Database, owner_email: str, foreign_email: str
) -> tuple[str, str]:
    now = datetime.now(UTC)
    async with database.sessions() as session, session.begin():
        owner = await session.scalar(select(User).where(User.email == owner_email))
        foreign = await session.scalar(select(User).where(User.email == foreign_email))
        assert owner is not None and foreign is not None
        first = await session.scalar(
            select(Collection).where(
                Collection.id == owner.default_collection_id,
                Collection.owner_user_id == owner.id,
            )
        )
        foreign_collection = await session.scalar(
            select(Collection).where(
                Collection.id == foreign.default_collection_id,
                Collection.owner_user_id == foreign.id,
            )
        )
        assert first is not None and foreign_collection is not None
        second = Collection(
            owner_user_id=owner.id,
            name="Secondary shelf",
            slug="secondary-shelf",
            is_default=False,
        )
        session.add(second)
        await session.flush()

        items: list[CollectionItem] = []
        for index in range(10):
            item = CollectionItem(
                id=UUID(int=10_000 + index),
                owner_user_id=owner.id,
                collection_id=first.id if index < 8 else second.id,
                name=f"Created item {index}",
                lifecycle_status="owned",
                holding_role="duplicate" if index == 4 else "collection",
                prototype_brand=(" " if index == 0 else "ЛАЗ" if index < 6 else "LIAZ"),
                series=None if index == 0 else "Series 1",
                model_manufacturer=None if index == 0 else "Maker",
                scale=" " if index == 1 else "1:43",
                created_at=now + timedelta(minutes=index),
            )
            items.append(item)
        session.add_all(items)
        await session.flush()

        for index, item in enumerate(items):
            if index != 2:
                session.add(
                    Acquisition(
                        collection_item_id=item.id,
                        owner_user_id=owner.id,
                        acquisition_type="other",
                    )
                )
            if index != 3:
                session.add(
                    Media(
                        owner_user_id=owner.id,
                        collection_item_id=item.id,
                        quarantine_storage_key=f"analytics/quarantine/{item.id}",
                        original_storage_key=f"analytics/original/{item.id}",
                        original_filename=f"{item.id}.jpg",
                        declared_media_type="image/jpeg",
                        detected_media_type="image/jpeg",
                        byte_size=100,
                        width=10,
                        height=10,
                        processing_status="ready",
                        upload_expires_at=now + timedelta(hours=1),
                    )
                )

        missing_photo_item = items[3]
        session.add_all(
            [
                Media(
                    owner_user_id=owner.id,
                    collection_item_id=missing_photo_item.id,
                    quarantine_storage_key="analytics/quarantine/failed",
                    original_filename="failed.jpg",
                    declared_media_type="image/jpeg",
                    processing_status="failed",
                    upload_expires_at=now + timedelta(hours=1),
                ),
                Media(
                    owner_user_id=owner.id,
                    collection_item_id=missing_photo_item.id,
                    quarantine_storage_key="analytics/quarantine/processing",
                    original_filename="processing.jpg",
                    declared_media_type="image/jpeg",
                    processing_status="processing",
                    upload_expires_at=now + timedelta(hours=1),
                ),
                Media(
                    owner_user_id=owner.id,
                    collection_item_id=missing_photo_item.id,
                    quarantine_storage_key="analytics/quarantine/deleted",
                    original_storage_key="analytics/original/deleted",
                    original_filename="deleted.jpg",
                    declared_media_type="image/jpeg",
                    detected_media_type="image/jpeg",
                    byte_size=100,
                    width=10,
                    height=10,
                    processing_status="ready",
                    upload_expires_at=now + timedelta(hours=1),
                    deleted_at=now,
                ),
            ]
        )
        session.add_all(
            [
                CollectionItem(
                    owner_user_id=owner.id,
                    collection_id=first.id,
                    name="Former item",
                    lifecycle_status="sold",
                    holding_role="collection",
                    prototype_brand="Former brand",
                    series="Former series",
                    archived_at=now,
                    created_at=now + timedelta(hours=1),
                ),
                CollectionItem(
                    owner_user_id=owner.id,
                    collection_id=first.id,
                    name="Deleted item",
                    lifecycle_status="sold",
                    holding_role="collection",
                    prototype_brand="Deleted brand",
                    series="Deleted series",
                    archived_at=now,
                    deleted_at=now,
                    purge_after=now + timedelta(days=30),
                    created_at=now + timedelta(hours=2),
                ),
                CollectionItem(
                    owner_user_id=foreign.id,
                    collection_id=foreign_collection.id,
                    name="Foreign item",
                    lifecycle_status="owned",
                    holding_role="collection",
                    prototype_brand="Foreign brand",
                    series="Foreign series",
                    created_at=now + timedelta(hours=3),
                ),
            ]
        )
        return str(first.id), str(second.id)


def _money(rows: list[dict[str, str]]) -> dict[str, Decimal]:
    return {row["currency"]: Decimal(str(row["amount"])) for row in rows}


async def _extend_selected_analytics_fixture(
    database: Database,
    *,
    owner_email: str,
    foreign_email: str,
    first_id: str,
    second_id: str,
) -> tuple[str, str]:
    now = datetime.now(UTC)
    async with database.sessions() as session, session.begin():
        owner = await session.scalar(select(User).where(User.email == owner_email))
        foreign = await session.scalar(select(User).where(User.email == foreign_email))
        assert owner is not None and foreign is not None
        first = await session.get(Collection, UUID(first_id))
        second = await session.get(Collection, UUID(second_id))
        foreign_collection = await session.scalar(
            select(Collection).where(
                Collection.id == foreign.default_collection_id,
                Collection.owner_user_id == foreign.id,
            )
        )
        assert first is not None and second is not None and foreign_collection is not None

        second_category = await session.scalar(
            select(CollectionCategory).where(
                CollectionCategory.collection_id == second.id,
                CollectionCategory.name == "Rare",
            )
        )
        assert second_category is not None
        second_category.is_active = False

        third = Collection(
            owner_user_id=owner.id,
            name="Aircraft models",
            slug="aircraft-models",
            is_default=False,
        )
        session.add(third)
        await session.flush()
        third_category = CollectionCategory(
            collection_id=third.id,
            owner_user_id=owner.id,
            name="Rare",
            sort_order=0,
        )
        session.add(third_category)
        await session.flush()

        manufacturer = CatalogueManufacturer(
            name=f"Analytics catalogue maker {owner.id}",
            normalized_name=f"analytics catalogue maker {owner.id}",
            editorial_state="published",
        )
        session.add(manufacturer)
        await session.flush()
        shared_catalogue = CatalogueItem(
            manufacturer_id=manufacturer.id,
            name=f"Shared analytics identity {owner.id}",
            normalized_name=f"shared analytics identity {owner.id}",
            editorial_state="published",
        )
        session.add(shared_catalogue)
        await session.flush()
        first_physical = await session.scalar(
            select(CollectionItem).where(
                CollectionItem.owner_user_id == owner.id,
                CollectionItem.name == "Long canonical curated model",
            )
        )
        second_physical = await session.scalar(
            select(CollectionItem).where(
                CollectionItem.owner_user_id == owner.id,
                CollectionItem.name == "Second collection item",
            )
        )
        zero_price_physical = await session.scalar(
            select(CollectionItem).where(
                CollectionItem.owner_user_id == owner.id,
                CollectionItem.name == "Exchanged",
            )
        )
        assert (
            first_physical is not None
            and second_physical is not None
            and zero_price_physical is not None
        )
        first_physical.catalogue_item_id = shared_catalogue.id
        second_physical.catalogue_item_id = shared_catalogue.id

        third_current = CollectionItem(
            owner_user_id=owner.id,
            collection_id=third.id,
            catalogue_item_id=shared_catalogue.id,
            name="EXCLUDED-C current item",
            lifecycle_status="owned",
            holding_role="collection",
            model_manufacturer="EXCLUDED-C manufacturer",
            scale="1:72",
            category_id=third_category.id,
            created_at=now + timedelta(days=10),
        )
        third_former = CollectionItem(
            owner_user_id=owner.id,
            collection_id=third.id,
            name="EXCLUDED-C former item",
            lifecycle_status="sold",
            holding_role="collection",
            archived_at=now,
        )
        third_deleted = CollectionItem(
            owner_user_id=owner.id,
            collection_id=third.id,
            name="DELETED-C sentinel",
            lifecycle_status="sold",
            holding_role="collection",
            model_manufacturer="DELETED-C manufacturer",
            archived_at=now,
            deleted_at=now,
            purge_after=now + timedelta(days=30),
        )
        foreign_item = CollectionItem(
            owner_user_id=foreign.id,
            collection_id=foreign_collection.id,
            name="FOREIGN analytics sentinel",
            lifecycle_status="owned",
            holding_role="collection",
            model_manufacturer="FOREIGN manufacturer",
        )
        session.add_all([third_current, third_former, third_deleted, foreign_item])
        await session.flush()

        session.add_all(
            [
                Acquisition(
                    collection_item_id=zero_price_physical.id,
                    owner_user_id=owner.id,
                    acquisition_type="purchase",
                    date_start=date(2024, 2, 2),
                    date_precision="exact_day",
                    date_display_text="2024-02-02",
                    seller_name="Zero seller",
                    source="Zero source",
                    price=Decimal("0.0000"),
                    currency="EUR",
                ),
                Acquisition(
                    collection_item_id=third_current.id,
                    owner_user_id=owner.id,
                    acquisition_type="purchase",
                    date_start=date(2025, 3, 4),
                    date_precision="exact_day",
                    date_display_text="2025-03-04",
                    seller_name="EXCLUDED-C seller",
                    source="EXCLUDED-C source",
                    price=Decimal("700.0000"),
                    currency="USD",
                ),
                Acquisition(
                    collection_item_id=foreign_item.id,
                    owner_user_id=foreign.id,
                    acquisition_type="purchase",
                    date_precision="unknown",
                    date_display_text="unknown",
                    seller_name="FOREIGN seller",
                    source="FOREIGN source",
                    price=Decimal("999.0000"),
                    currency="USD",
                ),
                Disposition(
                    collection_item_id=third_former.id,
                    owner_user_id=owner.id,
                    kind="sale",
                    occurred_start=date(2025, 5, 1),
                    occurred_precision="exact_day",
                    occurred_display_text="2025-05-01",
                    amount=Decimal("900.0000"),
                    currency="USD",
                    prior_holding_role="collection",
                ),
            ]
        )
        session.add_all(
            [
                Valuation(
                    collection_item_id=second_physical.id,
                    owner_user_id=owner.id,
                    valued_start=date(2025, 1, 1),
                    valued_precision="exact_day",
                    valued_display_text="2025-01-01",
                    amount=Decimal("9999.0000"),
                    currency="EUR",
                    voided_at=now,
                    void_reason="Synthetic void",
                ),
                Valuation(
                    collection_item_id=third_current.id,
                    owner_user_id=owner.id,
                    valued_start=date(2025, 3, 1),
                    valued_end=date(2025, 3, 31),
                    valued_precision="month",
                    valued_display_text="2025-03",
                    amount=Decimal("700.0000"),
                    currency="USD",
                ),
                CustomEvent(
                    collection_item_id=first_physical.id,
                    owner_user_id=owner.id,
                    event_type="repair",
                    occurred_precision="unknown",
                    occurred_display_text="unknown",
                    title="A repair",
                ),
                CustomEvent(
                    collection_item_id=second_physical.id,
                    owner_user_id=owner.id,
                    event_type="repair",
                    occurred_precision="unknown",
                    occurred_display_text="unknown",
                    title="B repair",
                ),
                CustomEvent(
                    collection_item_id=third_current.id,
                    owner_user_id=owner.id,
                    event_type="defect",
                    occurred_precision="unknown",
                    occurred_display_text="unknown",
                    title="EXCLUDED-C event",
                ),
                CustomEvent(
                    collection_item_id=foreign_item.id,
                    owner_user_id=foreign.id,
                    event_type="note",
                    occurred_precision="unknown",
                    occurred_display_text="unknown",
                    title="FOREIGN event",
                ),
                WishlistItem(
                    user_id=owner.id,
                    name="Dismissed B target",
                    target_collection_id=second.id,
                    dismissed_at=now,
                ),
                WishlistItem(
                    user_id=owner.id,
                    name="Active C target",
                    target_collection_id=third.id,
                    priority="normal",
                ),
            ]
        )
        return str(third.id), str(foreign_collection.id)


def _without_scope_metadata(data: dict[str, object]) -> dict[str, object]:
    comparable = deepcopy(data)
    comparable.pop("scope", None)
    overview = cast(dict[str, object], comparable["overview"])
    wishlist = cast(dict[str, object], overview["wishlist"])
    wishlist.pop("scope", None)
    return comparable


@pytest.mark.integration
async def test_canonical_analytics_scope_money_dates_categories_and_tenant_isolation(
    analytics_context: tuple[FastAPI, Database, Settings],
) -> None:
    app, database, settings = analytics_context
    transport = ASGITransport(app=app)
    async with (
        AsyncClient(transport=transport, base_url=ORIGIN) as owner_client,
        AsyncClient(transport=transport, base_url=ORIGIN) as foreign_client,
    ):
        await _register_verify_login(
            owner_client, database, settings, email="analytics-owner@example.com"
        )
        first_id, second_id = await _seed_canonical_analytics(
            database, "analytics-owner@example.com"
        )
        await _register_verify_login(
            foreign_client, database, settings, email="analytics-foreign@example.com"
        )

        response = await owner_client.get(
            "/api/v1/analytics/summary",
            params={"scope": "all", "period": "year", "valuation_scope": "curated"},
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["scope"] == {
            "kind": "all",
            "collection_id": None,
            "collection_name": None,
        }
        assert data["overview"]["state"] == {
            "curated": 2,
            "duplicates": 1,
            "sold": 1,
            "exchanged": 1,
            "gifted": 1,
            "lost": 1,
            "disposed": 0,
            "archived": 1,
        }
        assert data["overview"]["wishlist"]["active"] == 1
        assert data["overview"]["wishlist"]["high_priority"] == 1
        assert data["acquisitions"]["recorded_count"] == 4
        assert _money(data["acquisitions"]["purchase_spending"]) == {
            "EUR": Decimal("50.0000"),
            "RUB": Decimal("125.0000"),
        }
        assert data["acquisitions"]["insufficient_date_count"] == 2
        assert {row["key"] for row in data["acquisitions"]["sellers"]["values"]} == {
            "eBay",
            "ebay",
            "Collector fair",
        }
        assert data["dispositions"]["recorded_count"] == 4
        assert _money(data["dispositions"]["sale_proceeds"]) == {"RUB": Decimal("80.0000")}
        assert data["dispositions"]["insufficient_date_count"] == 2
        categories = data["composition"]["categories"]
        same_name = [row for row in categories if row["category_name"] == "Rare"]
        assert len(same_name) == 2
        assert {row["collection_id"] for row in same_name} == {first_id, second_id}
        assert {row["key"] for row in data["composition"]["manufacturers"]["values"]} == {
            "Maker",
            "maker",
        }
        assert _money(data["valuations"]["current"]["totals"]) == {
            "EUR": Decimal("50.0000"),
            "RUB": Decimal("120.0000"),
        }
        assert data["valuations"]["current"]["valued_item_count"] == 2
        assert _money(data["valuations"]["current"]["insufficient_date_current"]) == {
            "EUR": Decimal("20.0000")
        }
        assert _money(data["valuations"]["trend"]) == {
            "EUR": Decimal("30.0000"),
            "RUB": Decimal("120.0000"),
        }

        monthly = (
            await owner_client.get(
                "/api/v1/analytics/summary",
                params={"scope": "all", "period": "month", "valuation_scope": "duplicates"},
            )
        ).json()
        assert _money(monthly["acquisitions"]["undated_purchase_spending"]) == {
            "EUR": Decimal("50.0000"),
            "RUB": Decimal("25.0000"),
        }
        assert _money(monthly["valuations"]["current"]["totals"]) == {"RUB": Decimal("50.0000")}

        selected = await owner_client.get(
            "/api/v1/analytics/summary",
            params={"scope": "collection", "collection_id": first_id},
        )
        assert selected.status_code == 200
        assert selected.json()["overview"]["state"]["curated"] == 1
        assert selected.json()["overview"]["wishlist"]["scope"] == "target_collection"
        assert selected.json()["overview"]["wishlist"]["active"] == 1

        foreign_scope = await foreign_client.get(
            "/api/v1/analytics/summary",
            params={"scope": "collection", "collection_id": first_id},
        )
        assert foreign_scope.status_code == 404
        foreign_all = await foreign_client.get("/api/v1/analytics/summary")
        assert foreign_all.status_code == 200
        assert foreign_all.json()["overview"]["state"] == {
            "curated": 0,
            "duplicates": 0,
            "sold": 0,
            "exchanged": 0,
            "gifted": 0,
            "lost": 0,
            "disposed": 0,
            "archived": 0,
        }


@pytest.mark.integration
async def test_analytics_scope_contract_rejects_ambiguous_collection_identifier(
    analytics_context: tuple[FastAPI, Database, Settings],
) -> None:
    app, database, settings = analytics_context
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        await _register_verify_login(client, database, settings, email="scope-owner@example.com")
        collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
        invalid_all = await client.get(
            "/api/v1/analytics/summary",
            params={"scope": "all", "collection_id": collection_id},
        )
        missing_collection = await client.get(
            "/api/v1/analytics/summary", params={"scope": "collection"}
        )
        assert invalid_all.status_code == missing_collection.status_code == 422


@pytest.mark.integration
async def test_selected_owned_analytics_preserves_every_aggregate_and_wishlist_population(
    analytics_context: tuple[FastAPI, Database, Settings],
) -> None:
    app, database, settings = analytics_context
    transport = ASGITransport(app=app)
    async with (
        AsyncClient(transport=transport, base_url=ORIGIN) as owner_client,
        AsyncClient(transport=transport, base_url=ORIGIN) as foreign_client,
    ):
        await _register_verify_login(
            owner_client, database, settings, email="selected-analytics-owner@example.com"
        )
        first_id, second_id = await _seed_canonical_analytics(
            database, "selected-analytics-owner@example.com"
        )
        await _register_verify_login(
            foreign_client, database, settings, email="selected-analytics-foreign@example.com"
        )
        third_id, _ = await _extend_selected_analytics_fixture(
            database,
            owner_email="selected-analytics-owner@example.com",
            foreign_email="selected-analytics-foreign@example.com",
            first_id=first_id,
            second_id=second_id,
        )

        legacy = await owner_client.get(
            "/api/v1/analytics/summary",
            params={
                "scope": "collection",
                "collection_id": first_id,
                "period": "year",
                "valuation_scope": "curated",
            },
        )
        selected_single = await owner_client.get(
            "/api/v1/analytics/summary",
            params=[
                ("scope", "selected"),
                ("collection_id", first_id),
                ("period", "year"),
                ("valuation_scope", "curated"),
            ],
        )
        assert legacy.status_code == selected_single.status_code == 200
        assert _without_scope_metadata(legacy.json()) == _without_scope_metadata(
            selected_single.json()
        )
        assert selected_single.json()["scope"] == {
            "kind": "selected",
            "collection_id": None,
            "collection_name": None,
            "collections": [{"id": first_id, "name": "Road models"}],
        }

        selected_ab = await owner_client.get(
            "/api/v1/analytics/summary",
            params=[
                ("scope", "selected"),
                ("collection_id", second_id),
                ("collection_id", first_id),
                ("period", "year"),
                ("valuation_scope", "curated"),
            ],
        )
        assert selected_ab.status_code == 200, selected_ab.text
        data = selected_ab.json()
        assert [row["id"] for row in data["scope"]["collections"]] == sorted([first_id, second_id])
        assert data["overview"]["state"] == {
            "curated": 2,
            "duplicates": 1,
            "sold": 1,
            "exchanged": 1,
            "gifted": 1,
            "lost": 1,
            "disposed": 0,
            "archived": 1,
        }
        assert data["overview"]["wishlist"] == {
            "scope": "target_collections",
            "active": 1,
            "high_priority": 1,
            "fulfilled": 1,
            "dismissed": 1,
        }
        assert data["missing_metadata"]["population_count"] == 3
        assert data["acquisitions"]["recorded_count"] == 5
        assert _money(data["acquisitions"]["purchase_spending"]) == {
            "EUR": Decimal("50.0000"),
            "RUB": Decimal("125.0000"),
        }
        assert {row["key"] for row in data["acquisitions"]["sellers"]["values"]} == {
            "eBay",
            "ebay",
            "Collector fair",
            "Zero seller",
        }
        assert data["dispositions"]["recorded_count"] == 4
        assert _money(data["dispositions"]["sale_proceeds"]) == {"RUB": Decimal("80.0000")}
        assert (
            len(
                [row for row in data["composition"]["categories"] if row["category_name"] == "Rare"]
            )
            == 2
        )
        assert _money(data["valuations"]["current"]["totals"]) == {
            "EUR": Decimal("50.0000"),
            "RUB": Decimal("120.0000"),
        }
        assert data["valuations"]["current"]["valued_item_count"] == 2
        assert data["history"]["custom_events_by_type"] == [{"key": "repair", "count": 2}]
        serialized = selected_ab.text
        for sentinel in ("EXCLUDED-C", "DELETED-C", "FOREIGN"):
            assert sentinel not in serialized

        monthly = await owner_client.get(
            "/api/v1/analytics/summary",
            params=[
                ("scope", "selected"),
                ("collection_id", first_id),
                ("collection_id", second_id),
                ("period", "month"),
                ("valuation_scope", "duplicates"),
            ],
        )
        assert monthly.status_code == 200
        assert monthly.json()["acquisitions"]["insufficient_date_count"] == 3
        assert _money(monthly.json()["valuations"]["current"]["totals"]) == {
            "RUB": Decimal("50.0000")
        }
        selected_owned = await owner_client.get(
            "/api/v1/analytics/summary",
            params=[
                ("scope", "selected"),
                ("collection_id", first_id),
                ("collection_id", second_id),
                ("period", "year"),
                ("valuation_scope", "owned"),
            ],
        )
        assert _money(selected_owned.json()["valuations"]["current"]["totals"]) == {
            "EUR": Decimal("50.0000"),
            "RUB": Decimal("170.0000"),
        }

        all_response = await owner_client.get(
            "/api/v1/analytics/summary",
            params={"scope": "all", "period": "year", "valuation_scope": "curated"},
        )
        selected_all = await owner_client.get(
            "/api/v1/analytics/summary",
            params=[
                ("scope", "selected"),
                ("collection_id", third_id),
                ("collection_id", first_id),
                ("collection_id", second_id),
                ("period", "year"),
                ("valuation_scope", "curated"),
            ],
        )
        assert all_response.status_code == selected_all.status_code == 200
        all_data = all_response.json()
        selected_all_data = selected_all.json()
        assert selected_all_data["overview"]["state"] == all_data["overview"]["state"]
        for section in (
            "recent_additions",
            "missing_metadata",
            "acquisitions",
            "dispositions",
            "composition",
            "valuations",
            "history",
        ):
            assert selected_all_data[section] == all_data[section]
        assert selected_all_data["overview"]["wishlist"]["active"] == 2
        assert selected_all_data["overview"]["wishlist"]["fulfilled"] == 1
        assert selected_all_data["overview"]["wishlist"]["dismissed"] == 1
        assert all_data["overview"]["wishlist"]["dismissed"] == 2


@pytest.mark.integration
async def test_selected_analytics_scope_bounds_normalization_and_tenant_denial(
    analytics_context: tuple[FastAPI, Database, Settings],
) -> None:
    app, database, settings = analytics_context
    transport = ASGITransport(app=app)
    async with (
        AsyncClient(transport=transport, base_url=ORIGIN) as owner_client,
        AsyncClient(transport=transport, base_url=ORIGIN) as foreign_client,
        AsyncClient(transport=transport, base_url=ORIGIN) as guest_client,
    ):
        await _register_verify_login(
            owner_client, database, settings, email="selected-bounds-owner@example.com"
        )
        await _register_verify_login(
            foreign_client, database, settings, email="selected-bounds-foreign@example.com"
        )
        async with database.sessions() as session, session.begin():
            owner = await session.scalar(
                select(User).where(User.email == "selected-bounds-owner@example.com")
            )
            foreign = await session.scalar(
                select(User).where(User.email == "selected-bounds-foreign@example.com")
            )
            assert owner is not None and foreign is not None
            default_id = owner.default_collection_id
            foreign_id = foreign.default_collection_id
            assert default_id is not None and foreign_id is not None
            extra = [
                Collection(
                    owner_user_id=owner.id,
                    name=f"Bounded collection {index:02d}",
                    slug=f"bounded-collection-{index:02d}",
                    is_default=False,
                )
                for index in range(50)
            ]
            session.add_all(extra)
            await session.flush()
            owned_ids = sorted([str(default_id), *(str(row.id) for row in extra)])

        def selected_params(ids: list[str]) -> list[tuple[str, str]]:
            return [("scope", "selected"), *(("collection_id", value) for value in ids)]

        assert (await guest_client.get("/api/v1/analytics/summary")).status_code == 401
        assert (
            await owner_client.get(
                "/api/v1/analytics/summary",
                params=[("scope", "all"), ("collection_id", str(default_id))],
            )
        ).status_code == 422
        assert (
            await owner_client.get("/api/v1/analytics/summary", params={"scope": "selected"})
        ).status_code == 422
        assert (
            await owner_client.get(
                "/api/v1/analytics/summary", params=selected_params(["not-a-uuid"])
            )
        ).status_code == 422
        assert (
            await owner_client.get(
                "/api/v1/analytics/summary",
                params=[
                    ("scope", "collection"),
                    ("collection_id", owned_ids[0]),
                    ("collection_id", owned_ids[1]),
                ],
            )
        ).status_code == 422

        valid_fifty = await owner_client.get(
            "/api/v1/analytics/summary", params=selected_params(owned_ids[:50])
        )
        assert valid_fifty.status_code == 200, valid_fifty.text
        assert len(valid_fifty.json()["scope"]["collections"]) == 50
        assert (
            await owner_client.get("/api/v1/analytics/summary", params=selected_params(owned_ids))
        ).status_code == 422

        raw_hundred = await owner_client.get(
            "/api/v1/analytics/summary",
            params=selected_params([str(default_id)] * 100),
        )
        assert raw_hundred.status_code == 200
        assert raw_hundred.json()["scope"]["collections"] == [
            {"id": str(default_id), "name": "My Collection"}
        ]
        assert (
            await owner_client.get(
                "/api/v1/analytics/summary",
                params=selected_params([str(default_id)] * 101),
            )
        ).status_code == 422

        first_order = await owner_client.get(
            "/api/v1/analytics/summary",
            params=selected_params([owned_ids[1], owned_ids[0], owned_ids[1]]),
        )
        second_order = await owner_client.get(
            "/api/v1/analytics/summary",
            params=selected_params([owned_ids[0], owned_ids[1]]),
        )
        assert first_order.status_code == second_order.status_code == 200
        assert first_order.json() == second_order.json()

        missing_id = str(UUID(int=999_999))
        for denied_ids in (
            [str(foreign_id)],
            [str(default_id), str(foreign_id)],
            [missing_id],
        ):
            denied = await owner_client.get(
                "/api/v1/analytics/summary", params=selected_params(denied_ids)
            )
            assert denied.status_code == 404
            assert "Bounded collection" not in denied.text
            assert "My Collection" not in denied.text


@pytest.mark.integration
async def test_completion_metrics_are_bounded_current_owner_scoped_and_photo_safe(
    analytics_context: tuple[FastAPI, Database, Settings],
) -> None:
    app, database, settings = analytics_context
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as owner_client,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as foreign_client,
    ):
        await _register_verify_login(
            owner_client, database, settings, email="completion-owner@example.com"
        )
        await _register_verify_login(
            foreign_client, database, settings, email="completion-foreign@example.com"
        )
        first_id, second_id = await _seed_completion_metrics(
            database, "completion-owner@example.com", "completion-foreign@example.com"
        )

        response = await owner_client.get("/api/v1/analytics/summary")
        assert response.status_code == 200, response.text
        data = response.json()
        assert [row["name"] for row in data["recent_additions"]] == [
            f"Created item {index}" for index in range(9, 1, -1)
        ]
        assert data["missing_metadata"] == {
            "population_count": 10,
            "missing_manufacturer": 1,
            "missing_scale": 1,
            "no_acquisition": 1,
            "no_usable_photo": 1,
        }
        brands = {
            row["key"]: row["count"] for row in data["composition"]["prototype_brands"]["values"]
        }
        assert brands == {"ЛАЗ": 5, "LIAZ": 4, "Former brand": 1}
        assert data["composition"]["prototype_brands"]["unknown_count"] == 1
        series = {row["key"]: row["count"] for row in data["composition"]["series"]["values"]}
        assert series == {"Series 1": 9, "Former series": 1}
        assert data["composition"]["series"]["unknown_count"] == 1
        assert "Deleted brand" not in brands
        assert "Foreign brand" not in brands

        selected = await owner_client.get(
            "/api/v1/analytics/summary",
            params={"scope": "collection", "collection_id": second_id},
        )
        assert selected.status_code == 200, selected.text
        selected_data = selected.json()
        assert [row["name"] for row in selected_data["recent_additions"]] == [
            "Created item 9",
            "Created item 8",
        ]
        assert selected_data["missing_metadata"] == {
            "population_count": 2,
            "missing_manufacturer": 0,
            "missing_scale": 0,
            "no_acquisition": 0,
            "no_usable_photo": 0,
        }

        foreign_scope = await foreign_client.get(
            "/api/v1/analytics/summary",
            params={"scope": "collection", "collection_id": first_id},
        )
        assert foreign_scope.status_code == 404


@pytest.mark.integration
async def test_synthetic_scale_queries_remain_bounded(
    analytics_context: tuple[FastAPI, Database, Settings],
) -> None:
    app, database, settings = analytics_context
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        await _register_verify_login(client, database, settings, email="scale-owner@example.com")
        async with database.sessions() as session, session.begin():
            owner = await session.scalar(
                select(User).where(User.email == "scale-owner@example.com")
            )
            assert owner is not None
            seeded = await seed_synthetic_collection(
                session,
                owner_user_id=owner.id,
                default_collection_id=owner.default_collection_id,
                item_count=int(os.getenv("SMC_ANALYTICS_SCALE_ITEMS", "3000")),
            )

        statements = 0

        def count_statement(*_args: object) -> None:
            nonlocal statements
            statements += 1

        event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
        try:
            analytics = await client.get(
                "/api/v1/analytics/summary",
                params={"scope": "all", "period": "year"},
            )
        finally:
            event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)
        assert analytics.status_code == 200, analytics.text
        assert analytics.json()["overview"]["state"]["curated"] > 0
        assert statements <= 45

        first_collection_id = str(cast(list[UUID], seeded["collection_ids"])[0])
        listing = await client.get(
            f"/api/v1/collections/{first_collection_id}/items",
            params={"page_size": 100, "sort_by": "name"},
        )
        search = await client.get(
            "/api/v1/search/items", params={"q": "Synthetic transport", "page_size": 50}
        )
        wishlist = await client.get("/api/v1/wishlist", params={"page_size": 100})
        timeline = await client.get(f"/api/v1/items/{seeded['first_item_id']}/timeline")
        assert listing.status_code == search.status_code == wishlist.status_code == 200
        assert timeline.status_code == 200
        assert len(listing.json()["items"]) <= 100
        assert len(search.json()["items"]) <= 50
        assert len(wishlist.json()["items"]) <= 100
