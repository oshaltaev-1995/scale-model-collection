"""PostgreSQL regressions for Platform P2.3a persistence invariants."""

from collections.abc import AsyncIterator
from datetime import date
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.destructive_safety import isolated_database_url

from scale_model_collection.database import Database


def _database_url() -> str:
    return isolated_database_url()


@pytest.fixture
async def integrity_rows() -> AsyncIterator[tuple[Database, dict[str, UUID]]]:
    database = Database(_database_url())
    ids = {
        "owner": uuid4(),
        "collection": uuid4(),
        "item": uuid4(),
        "acquisition": uuid4(),
        "packaging": uuid4(),
        "valuation": uuid4(),
        "disposition": uuid4(),
        "custom_event": uuid4(),
    }
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE auth_rate_limits, audit_events, background_jobs, password_reset_tokens, "
                "email_verification_tokens, sessions, media_derivatives, media, custom_events, "
                "dispositions, valuations, item_characteristic_values, packaging_records, "
                "acquisitions, collection_items, characteristic_definitions, collection_categories, "
                "wishlist_items, collections, users RESTART IDENTITY CASCADE"
            )
        )
        await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await connection.execute(
            text(
                "INSERT INTO users "
                "(id, default_collection_id, email, password_hash, preferred_locale, "
                "preferred_currency, status) "
                "VALUES (:owner, :collection, 'p2.3a@example.test', 'not-a-real-hash', "
                "'en', 'EUR', 'active')"
            ),
            ids,
        )
        await connection.execute(
            text(
                "INSERT INTO collections (id, owner_user_id, name, slug, is_default) "
                "VALUES (:collection, :owner, 'P2.3a', 'p2-3a', true)"
            ),
            ids,
        )
        await connection.execute(
            text(
                "INSERT INTO collection_items "
                "(id, owner_user_id, collection_id, name, lifecycle_status, holding_role, "
                "production_start, production_end, production_precision) "
                "VALUES (:item, :owner, :collection, 'Integrity item', 'owned', 'collection', "
                "DATE '2024-01-01', DATE '2024-12-31', 'year')"
            ),
            ids,
        )
        await connection.execute(
            text(
                "INSERT INTO acquisitions "
                "(id, collection_item_id, owner_user_id, acquisition_type, date_start, date_end, "
                "date_precision, price, currency) "
                "VALUES (:acquisition, :item, :owner, 'purchase', DATE '2024-02-01', "
                "DATE '2024-02-29', 'month', 1, 'EUR')"
            ),
            ids,
        )
        await connection.execute(
            text(
                "INSERT INTO packaging_records "
                "(id, collection_item_id, owner_user_id, presence, kind, condition, "
                "acquired_start, acquired_end, acquired_precision, acquisition_price, currency) "
                "VALUES (:packaging, :item, :owner, 'present', 'unknown', 'unknown', "
                "DATE '2024-01-01', DATE '2024-12-31', 'year', 1, 'EUR')"
            ),
            ids,
        )
        for table, row_id, prefix, extra in (
            ("valuations", "valuation", "valued", ", amount, currency"),
            (
                "dispositions",
                "disposition",
                "occurred",
                ", kind, prior_holding_role",
            ),
            ("custom_events", "custom_event", "occurred", ", event_type"),
        ):
            extra_values = {
                "valuations": ", 1, 'EUR'",
                "dispositions": ", 'gift', 'collection'",
                "custom_events": ", 'note'",
            }[table]
            await connection.execute(
                text(
                    f"INSERT INTO {table} "  # noqa: S608 -- table/column names are fixed fixtures
                    f"(id, collection_item_id, owner_user_id, {prefix}_start, {prefix}_end, "
                    f"{prefix}_precision{extra}) "
                    f"VALUES (:{row_id}, :item, :owner, DATE '2024-03-01', NULL, "
                    f"'exact_day'{extra_values})"
                ),
                ids,
            )
    try:
        yield database, ids
    finally:
        await database.dispose()


DATE_TARGETS = (
    ("collection_items", "item", "production", True),
    ("acquisitions", "acquisition", "date", True),
    ("packaging_records", "packaging", "acquired", True),
    ("valuations", "valuation", "valued", False),
    ("dispositions", "disposition", "occurred", False),
    ("custom_events", "custom_event", "occurred", False),
)

VALID_SHAPES = (
    (date(2024, 3, 4), None, "exact_day", None),
    (date(2024, 3, 4), date(2024, 3, 4), "exact_day", "4 March 2024"),
    (date(2024, 2, 1), date(2024, 2, 29), "month", "February 2024"),
    (date(2024, 2, 1), date(2024, 12, 31), "month", "Existing API month shape"),
    (date(2024, 1, 1), date(2024, 12, 31), "year", "2024"),
    (date(2020, 1, 1), date(2024, 12, 31), "range", "2020–2024"),
    (date(2024, 1, 1), None, "approximate", "approximately 2024"),
    (None, None, "unknown", "date unknown"),
)

INVALID_SHAPES = (
    (date(2024, 1, 1), None, "unknown", None),
    (None, None, "exact_day", None),
    (date(2024, 1, 1), date(2024, 1, 2), "exact_day", None),
    (date(2024, 2, 2), date(2024, 2, 29), "month", None),
    (date(2024, 2, 1), date(2024, 2, 28), "month", None),
    (date(2024, 2, 1), date(2024, 12, 31), "year", None),
    (date(2024, 1, 1), date(2024, 12, 30), "year", None),
    (date(2024, 1, 1), None, "range", None),
    (date(2024, 2, 1), date(2024, 1, 1), "range", None),
    (date(2024, 1, 1), None, "approximate", None),
    (None, None, "approximate", "approximately 2024"),
)


async def _set_date(
    database: Database,
    *,
    table: str,
    row_id: UUID,
    prefix: str,
    shape: tuple[date | None, date | None, str | None, str | None],
) -> None:
    start, end, precision, display = shape
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                f"UPDATE {table} SET {prefix}_start = :start, {prefix}_end = :end, "  # noqa: S608
                f"{prefix}_precision = :precision, {prefix}_display_text = :display "
                "WHERE id = :row_id"
            ),
            {
                "start": start,
                "end": end,
                "precision": precision,
                "display": display,
                "row_id": row_id,
            },
        )


@pytest.mark.integration
async def test_historical_date_constraints_accept_all_canonical_shapes(
    integrity_rows: tuple[Database, dict[str, UUID]],
) -> None:
    database, ids = integrity_rows
    for table, id_key, prefix, optional in DATE_TARGETS:
        for shape in VALID_SHAPES:
            await _set_date(database, table=table, row_id=ids[id_key], prefix=prefix, shape=shape)
        if optional:
            await _set_date(
                database,
                table=table,
                row_id=ids[id_key],
                prefix=prefix,
                shape=(None, None, None, None),
            )


@pytest.mark.integration
async def test_historical_date_constraints_reject_every_noncanonical_shape(
    integrity_rows: tuple[Database, dict[str, UUID]],
) -> None:
    database, ids = integrity_rows
    for table, id_key, prefix, optional in DATE_TARGETS:
        shapes = INVALID_SHAPES + (((date(2024, 1, 1), None, None, None),) if optional else ())
        shapes += ((None, None, None, "orphan display"),) if optional else ()
        for shape in shapes:
            with pytest.raises(IntegrityError):
                await _set_date(
                    database,
                    table=table,
                    row_id=ids[id_key],
                    prefix=prefix,
                    shape=shape,
                )


@pytest.mark.integration
async def test_acquisition_and_packaging_currency_constraints(
    integrity_rows: tuple[Database, dict[str, UUID]],
) -> None:
    database, ids = integrity_rows
    for table, id_key, amount_column in (
        ("acquisitions", "acquisition", "price"),
        ("packaging_records", "packaging", "acquisition_price"),
    ):
        for currency in ("eur", "EU1"):
            with pytest.raises(IntegrityError):
                async with database.engine.begin() as connection:
                    await connection.execute(
                        text(f"UPDATE {table} SET currency = :currency WHERE id = :row_id"),  # noqa: S608
                        {"currency": currency, "row_id": ids[id_key]},
                    )
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    f"UPDATE {table} SET {amount_column} = NULL, currency = NULL WHERE id = :row_id"  # noqa: S608
                ),
                {"row_id": ids[id_key]},
            )
            await connection.execute(
                text(
                    f"UPDATE {table} SET {amount_column} = 1, currency = 'USD' WHERE id = :row_id"  # noqa: S608
                ),
                {"row_id": ids[id_key]},
            )
