"""Deterministic non-private collection generator for query and scale validation."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import insert
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.models import (
    Acquisition,
    CharacteristicDefinition,
    Collection,
    CollectionCategory,
    CollectionItem,
    CustomEvent,
    Disposition,
    ItemCharacteristicValue,
    Media,
    MediaDerivative,
    PackagingRecord,
    Valuation,
    WishlistItem,
)


async def _insert_chunks(
    session: AsyncSession, model: type[object], rows: list[dict[str, object]], size: int = 500
) -> None:
    for offset in range(0, len(rows), size):
        await session.execute(insert(model), rows[offset : offset + size])


async def seed_synthetic_collection(
    session: AsyncSession,
    *,
    owner_user_id: UUID,
    default_collection_id: UUID,
    item_count: int = 3_000,
) -> dict[str, object]:
    """Seed several thousand coherent rows without using the private reference workbook."""
    if item_count < 100:
        raise ValueError("scale dataset must contain at least 100 items")
    now = datetime.now(UTC)
    collection_ids = [default_collection_id, *(uuid4() for _ in range(4))]
    await session.execute(
        insert(Collection),
        [
            {
                "id": collection_id,
                "owner_user_id": owner_user_id,
                "name": f"Synthetic collection {index + 1}",
                "slug": f"synthetic-collection-{index + 1}",
                "description": "Generated scale-test collection",
                "is_default": index == 0,
            }
            for index, collection_id in enumerate(collection_ids)
            if index > 0
        ],
    )
    category_ids: dict[UUID, list[UUID]] = {}
    definition_ids: dict[UUID, UUID] = {}
    category_rows: list[dict[str, object]] = []
    definition_rows: list[dict[str, object]] = []
    for collection_id in collection_ids:
        category_ids[collection_id] = [uuid4(), uuid4()]
        for index, category_id in enumerate(category_ids[collection_id]):
            category_rows.append(
                {
                    "id": category_id,
                    "collection_id": collection_id,
                    "owner_user_id": owner_user_id,
                    "name": "Rare" if index == 0 else "Reference",
                    "sort_order": index,
                    "is_active": True,
                }
            )
        definition_id = uuid4()
        definition_ids[collection_id] = definition_id
        definition_rows.append(
            {
                "id": definition_id,
                "collection_id": collection_id,
                "owner_user_id": owner_user_id,
                "name": "Synthetic specialist characteristic",
                "value_type": "text",
                "options_json": None,
                "sort_order": 0,
                "is_active": True,
            }
        )
    await _insert_chunks(session, CollectionCategory, category_rows)
    await _insert_chunks(session, CharacteristicDefinition, definition_rows)

    item_rows: list[dict[str, object]] = []
    acquisition_rows: list[dict[str, object]] = []
    packaging_rows: list[dict[str, object]] = []
    valuation_rows: list[dict[str, object]] = []
    disposition_rows: list[dict[str, object]] = []
    event_rows: list[dict[str, object]] = []
    characteristic_rows: list[dict[str, object]] = []
    media_rows: list[dict[str, object]] = []
    derivative_rows: list[dict[str, object]] = []
    item_ids: list[UUID] = []
    terminal_states = ("sold", "exchanged", "gifted", "lost")
    disposition_kinds = {
        "sold": "sale",
        "exchanged": "exchange",
        "gifted": "gift",
        "lost": "lost",
    }
    precisions = ("exact_day", "month", "year", "approximate", "unknown")
    acquisition_types = ("purchase", "gift", "exchange", "inheritance", "other")
    for index in range(item_count):
        item_id = uuid4()
        item_ids.append(item_id)
        collection_id = collection_ids[index % len(collection_ids)]
        lifecycle = terminal_states[index % 4] if index % 8 == 0 else "owned"
        holding_role = "duplicate" if lifecycle == "owned" and index % 7 == 0 else "collection"
        archived_at = now if lifecycle != "owned" and index % 16 == 0 else None
        deleted_at = now if archived_at is not None and index % 992 == 0 else None
        item_rows.append(
            {
                "id": item_id,
                "owner_user_id": owner_user_id,
                "collection_id": collection_id,
                "name": f"Synthetic transport model {index:05d} with bounded long text",
                "lifecycle_status": lifecycle,
                "holding_role": holding_role,
                "vehicle_type": ("car", "bus", "railway", None)[index % 4],
                "model_manufacturer": ("Synthetic Works", "Example Models", "synthetic works")[
                    index % 3
                ],
                "scale": ("1:18", "1:43", "1:64", "H0", None)[index % 5],
                "condition": ("mint", "excellent", "good", None)[index % 4],
                "category_id": category_ids[collection_id][index % 2],
                "description": "Synthetic descriptive text " * (1 + index % 3),
                "private_notes": "Generated private test note; never sourced from owner data.",
                "archived_at": archived_at,
                "deleted_at": deleted_at,
                "purge_after": deleted_at + timedelta(days=30) if deleted_at else None,
            }
        )
        if lifecycle != "owned":
            kind = disposition_kinds[lifecycle]
            disposition_rows.append(
                {
                    "id": uuid4(),
                    "collection_item_id": item_id,
                    "owner_user_id": owner_user_id,
                    "kind": kind,
                    "occurred_start": date(2020 + index % 6, 1 + index % 12, 1),
                    "occurred_end": (
                        date(2020 + index % 6 + (index % 12 == 11), (index + 1) % 12 + 1, 1)
                        - timedelta(days=1)
                    ),
                    "occurred_precision": "month",
                    "occurred_display_text": f"{2020 + index % 6}-{1 + index % 12:02d}",
                    "amount": Decimal(100 + index % 200) if kind == "sale" else None,
                    "currency": ("RUB", "EUR")[index % 2] if kind == "sale" else None,
                    "prior_holding_role": "collection",
                }
            )
        if index % 2 == 0:
            precision = precisions[index % len(precisions)]
            year = 2018 + index % 8
            month = 1 + index % 12
            start = None if precision == "unknown" else date(year, month, 1)
            end = None
            if precision == "month" and start is not None:
                next_month = date(year + (month == 12), month % 12 + 1, 1)
                end = next_month - timedelta(days=1)
            elif precision == "year":
                start, end = date(year, 1, 1), date(year, 12, 31)
            elif precision == "approximate":
                start, end = date(year, 1, 1), date(year, 12, 31)
            acquisition_type = acquisition_types[index % len(acquisition_types)]
            has_money = acquisition_type == "purchase" and index % 6 != 0
            acquisition_rows.append(
                {
                    "id": uuid4(),
                    "collection_item_id": item_id,
                    "owner_user_id": owner_user_id,
                    "acquisition_type": acquisition_type,
                    "date_start": start,
                    "date_end": end,
                    "date_precision": precision,
                    "date_display_text": "unknown" if start is None else f"Synthetic {year}",
                    "seller_name": f"Synthetic seller {index % 40}",
                    "source": f"Synthetic source {index % 12}",
                    "price": Decimal(10 + index % 500) if has_money else None,
                    "currency": ("RUB", "EUR", "USD")[index % 3] if has_money else None,
                    "notes": None,
                }
            )
        if index % 4 == 0:
            packaging_rows.append(
                {
                    "id": uuid4(),
                    "collection_item_id": item_id,
                    "owner_user_id": owner_user_id,
                    "presence": ("present", "none", "unknown")[index % 3],
                    "kind": "unknown",
                    "condition": "unknown",
                    "description": "Synthetic packaging description",
                }
            )
        if index % 3 == 0:
            year = 2020 + index % 6
            precision = precisions[index % len(precisions)]
            month = 1 + index % 12
            start = None if precision == "unknown" else date(year, month, 1)
            end = None
            if precision == "month" and start is not None:
                end = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
            elif precision in {"year", "approximate"}:
                start, end = date(year, 1, 1), date(year, 12, 31)
            valuation_rows.append(
                {
                    "id": uuid4(),
                    "collection_item_id": item_id,
                    "owner_user_id": owner_user_id,
                    "valued_start": start,
                    "valued_end": end,
                    "valued_precision": precision,
                    "valued_display_text": "unknown" if start is None else f"Synthetic {year}",
                    "amount": Decimal(100 + index % 2_000),
                    "currency": ("RUB", "EUR", "USD")[index % 3],
                }
            )
        if index % 5 == 0:
            event_rows.append(
                {
                    "id": uuid4(),
                    "collection_item_id": item_id,
                    "owner_user_id": owner_user_id,
                    "event_type": ("repair", "restoration", "note")[index % 3],
                    "occurred_start": date(2024, 1 + index % 12, 1),
                    "occurred_end": (
                        date(2024 + (index % 12 == 11), (index + 1) % 12 + 1, 1) - timedelta(days=1)
                    ),
                    "occurred_precision": "month",
                    "occurred_display_text": f"2024-{1 + index % 12:02d}",
                    "title": "Synthetic history event",
                }
            )
        if index % 7 == 0:
            characteristic_rows.append(
                {
                    "id": uuid4(),
                    "collection_item_id": item_id,
                    "definition_id": definition_ids[collection_id],
                    "collection_id": collection_id,
                    "owner_user_id": owner_user_id,
                    "value_json": f"Variant {index % 20}",
                }
            )
        if index % 20 == 0:
            media_id = uuid4()
            media_rows.append(
                {
                    "id": media_id,
                    "owner_user_id": owner_user_id,
                    "collection_item_id": item_id,
                    "quarantine_storage_key": f"synthetic/quarantine/{media_id}",
                    "original_storage_key": f"synthetic/original/{media_id}",
                    "original_filename": f"synthetic-{index}.jpg",
                    "declared_media_type": "image/jpeg",
                    "detected_media_type": "image/jpeg",
                    "byte_size": 1_024,
                    "width": 640,
                    "height": 480,
                    "processing_status": "ready",
                    "sort_order": 0,
                    "is_primary": False,
                    "upload_expires_at": now + timedelta(days=1),
                }
            )
            derivative_rows.append(
                {
                    "id": uuid4(),
                    "media_id": media_id,
                    "kind": "thumbnail",
                    "storage_key": f"synthetic/thumbnail/{media_id}",
                    "media_type": "image/webp",
                    "byte_size": 512,
                    "width": 320,
                    "height": 240,
                }
            )
    await _insert_chunks(session, CollectionItem, item_rows)
    await _insert_chunks(session, Acquisition, acquisition_rows)
    await _insert_chunks(session, PackagingRecord, packaging_rows)
    await _insert_chunks(session, Valuation, valuation_rows)
    await _insert_chunks(session, Disposition, disposition_rows)
    await _insert_chunks(session, CustomEvent, event_rows)
    await _insert_chunks(session, ItemCharacteristicValue, characteristic_rows)
    await _insert_chunks(session, Media, media_rows)
    await _insert_chunks(session, MediaDerivative, derivative_rows)
    wishlist_rows = [
        {
            "id": uuid4(),
            "user_id": owner_user_id,
            "name": f"Synthetic wishlist target {index:04d}",
            "priority": ("low", "normal", "high")[index % 3],
            "target_collection_id": collection_ids[index % len(collection_ids)],
            "dismissed_at": now if index % 11 == 0 else None,
        }
        for index in range(min(250, max(50, item_count // 20)))
    ]
    await _insert_chunks(session, WishlistItem, wishlist_rows)
    return {
        "item_count": item_count,
        "collection_ids": collection_ids,
        "first_item_id": item_ids[1],
    }
