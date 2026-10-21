"""Bounded regression coverage for the reviewed Russian title corrections."""

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.integration.test_catalogue import catalogue_context  # noqa: F401

from scale_model_collection.catalogue_domain import (
    CatalogueMutationService,
    normalize_catalogue_name,
)
from scale_model_collection.catalogue_editorial_titles import (
    CORRECTIONS,
    reconcile_editorial_titles,
)
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import AuditEvent, CatalogueItem


@pytest.mark.integration
async def test_editorial_title_reconciliation_is_guarded_audited_and_idempotent(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    _client, database, _settings = catalogue_context
    async with database.sessions.begin() as session:
        service = CatalogueMutationService(session)
        manufacturer = await service.create_manufacturer("Editorial title source")
        for index, correction in enumerate(CORRECTIONS):
            canonical = f"Canonical source title {index}"
            session.add(
                CatalogueItem(
                    id=correction.item_id,
                    manufacturer_id=manufacturer.id,
                    name=canonical,
                    normalized_name=normalize_catalogue_name(canonical)[1],
                    display_name_ru=correction.expected_current,
                    normalized_display_name_ru=normalize_catalogue_name(
                        correction.expected_current
                    )[1],
                )
            )

    async with database.sessions.begin() as session:
        preview = await reconcile_editorial_titles(
            session, apply=False, operator_ref="catalogue-ui-completion-test"
        )
    assert preview.updated_count == 4
    assert preview.conflict_count == 0

    async with database.sessions.begin() as session:
        applied = await reconcile_editorial_titles(
            session, apply=True, operator_ref="catalogue-ui-completion-test"
        )
    assert applied.updated_count == 4
    assert applied.conflict_count == 0

    async with database.sessions.begin() as session:
        repeated = await reconcile_editorial_titles(
            session, apply=True, operator_ref="catalogue-ui-completion-test"
        )
    assert repeated.updated_count == 0
    assert repeated.already_matching_count == 4

    async with database.sessions() as session:
        rows = {
            row.id: row
            for row in await session.scalars(
                select(CatalogueItem).where(
                    CatalogueItem.id.in_([correction.item_id for correction in CORRECTIONS])
                )
            )
        }
        event_count = int(
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(AuditEvent.action == "catalogue.editorial_title_ru_reconciled")
            )
            or 0
        )
    for index, correction in enumerate(CORRECTIONS):
        assert rows[correction.item_id].name == f"Canonical source title {index}"
        assert rows[correction.item_id].display_name_ru == correction.corrected
    assert event_count == 4
