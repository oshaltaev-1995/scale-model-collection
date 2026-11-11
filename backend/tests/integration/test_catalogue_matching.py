"""PostgreSQL/API acceptance coverage for advisory P3.3 Catalogue matching."""

from collections.abc import AsyncIterator
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text
from tests.destructive_safety import isolated_database_url
from tests.integration.test_collections_items import _register_verify_login

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    AuditEvent,
    CatalogueIngestionBatch,
    CatalogueItem,
    CatalogueItemSourceLink,
    CatalogueMatchDismissal,
    CatalogueSource,
    CatalogueSourceRecord,
    CollectionItem,
)

ORIGIN = "http://testserver"


@pytest.fixture
async def matching_context() -> AsyncIterator[tuple[AsyncClient, Database, Settings]]:
    database_url = isolated_database_url()
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(database_url),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
    )
    database = Database(database_url)
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE users, catalogue_manufacturers, catalogue_brands, "
                "catalogue_scales RESTART IDENTITY CASCADE"
            )
        )
    async with AsyncClient(
        transport=ASGITransport(app=create_app(settings=settings, database=database)),
        base_url=ORIGIN,
    ) as client:
        yield client, database, settings
    await database.dispose()


async def _seed_matching_catalogue(database: Database) -> dict[str, UUID]:
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        tantal = await mutation.create_manufacturer("ПО «Тантал»")
        radon = await mutation.create_manufacturer("Радон")
        deagostini = await mutation.create_manufacturer("DeAgostini")
        duplicate_maker = await mutation.create_manufacturer("Duplicate maker")
        scale = await mutation.create_scale(43)
        series = await mutation.create_series(deagostini.id, "Автолегенды СССР")
        deagostini.display_name_ru = "ДеАгостини"
        series.display_name_en = "Soviet Autolegends"
        a11 = await mutation.create_item(
            manufacturer_id=tantal.id,
            scale_id=scale.id,
            name="ВАЗ-2102",
        )
        a12 = await mutation.create_item(
            manufacturer_id=tantal.id,
            scale_id=scale.id,
            name="Иж-Москвич-Комби",
        )
        issue = await mutation.create_item(
            manufacturer_id=deagostini.id,
            series_id=series.id,
            scale_id=scale.id,
            name="Москвич-407",
            issue_number="1",
            prototype_model="407",
        )
        await mutation.add_alias(issue.id, "Moskvich 407")
        duplicate_one = await mutation.create_item(
            manufacturer_id=duplicate_maker.id,
            scale_id=scale.id,
            name="Same model",
        )
        duplicate_two = await mutation.create_item(
            manufacturer_id=duplicate_maker.id,
            scale_id=scale.id,
            name="Same model",
        )

        source = CatalogueSource(
            source_key="saratov.project-curated-workbook",
            name="Saratov test source",
            source_type="structured_file",
            adapter_key="structured-file.saratov-curated-workbook",
            locale="ru",
        )
        session.add(source)
        await session.flush()
        batch = CatalogueIngestionBatch(
            source_id=source.id,
            request_key="tests:p3.3:saratov",
            status="closed",
            parser_version="saratov-curated-workbook-1",
            snapshot_complete=False,
        )
        session.add(batch)
        await session.flush()

        async def add_saratov_record(
            catalogue_item: CatalogueItem,
            model_number: str,
        ) -> CatalogueSourceRecord:
            record = CatalogueSourceRecord(
                batch_id=batch.id,
                source_id=source.id,
                source_record_key=f"saratov:numbered:{model_number}",
                identity_kind="opaque",
                identity_stability="stable",
                external_key=model_number,
                raw_payload_json={"model_number": model_number},
                raw_record_sha256=model_number.encode().ljust(32, b"0")[:32],
                candidate_json={
                    "candidate_type": "saratov_item",
                    "model_number": model_number,
                },
                candidate_sha256=model_number.encode().ljust(32, b"1")[:32],
                status="applied",
                proposed_action="create",
                target_catalogue_item_id=catalogue_item.id,
            )
            session.add(record)
            await session.flush()
            session.add(
                CatalogueItemSourceLink(
                    source_id=source.id,
                    source_record_key=record.source_record_key,
                    catalogue_item_id=catalogue_item.id,
                    first_seen_record_id=record.id,
                    latest_seen_record_id=record.id,
                    last_applied_record_id=record.id,
                )
            )
            return record

        a11_record = await add_saratov_record(a11, "A11")
        a12_record = await add_saratov_record(a12, "A12")
        article = await mutation.resolve_or_create_article_code(
            namespace_key="saratov",
            display_code="С-СО-51Д",
        )
        await mutation.create_article_assignment(
            article_code_id=article.id,
            catalogue_item_id=a11.id,
            source_record_id=a11_record.id,
            source_fact_key="article:51d",
        )
        await mutation.create_article_assignment(
            article_code_id=article.id,
            catalogue_item_id=a12.id,
            source_record_id=a12_record.id,
            source_fact_key="article:51d",
        )
        await mutation.create_production_assignment(
            catalogue_item_id=a11.id,
            manufacturer_id=radon.id,
            role="produced_by",
            source_record_id=a11_record.id,
            source_fact_key="production:radon",
        )
        return {
            "a11": a11.id,
            "a12": a12.id,
            "issue": issue.id,
            "duplicate_one": duplicate_one.id,
            "duplicate_two": duplicate_two.id,
        }


async def _create_item(
    client: AsyncClient,
    headers: dict[str, str],
    collection_id: str,
    **values: object,
) -> dict[str, object]:
    response = await client.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=headers,
        json=values,
    )
    assert response.status_code == 201
    return response.json()


@pytest.mark.integration
async def test_matching_signals_preserve_saratov_context_and_ambiguity(
    matching_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = matching_context
    ids = await _seed_matching_catalogue(database)
    headers = await _register_verify_login(
        client,
        database,
        settings,
        email="matching-signals@example.com",
    )
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]

    saratov = await _create_item(
        client,
        headers,
        collection_id,
        name="My physical A11",
        model_manufacturer="РАДОН",
        model_number="A11",
        scale="1/43",
    )
    response = await client.get(f"/api/v1/items/{saratov['id']}/catalogue-suggestions")
    assert response.status_code == 200
    suggestion = response.json()["suggestions"][0]
    assert suggestion["catalogue_item"]["id"] == str(ids["a11"])
    assert suggestion["strength"] == "strong"
    assert "exact_saratov_number" in suggestion["reasons"]
    assert "manufacturer_history_match" in suggestion["reasons"]
    assert (await client.get(f"/api/v1/items/{saratov['id']}")).json()["catalogue_item_id"] is None

    wrong_context = await _create_item(
        client,
        headers,
        collection_id,
        name="Unknown physical model",
        model_manufacturer="Unrelated factory",
        model_number="A11",
    )
    wrong = await client.get(f"/api/v1/items/{wrong_context['id']}/catalogue-suggestions")
    assert all(
        row["catalogue_item"]["id"] != str(ids["a11"]) for row in wrong.json()["suggestions"]
    )

    reused = await _create_item(
        client,
        headers,
        collection_id,
        name="Unknown Saratov model",
        model_manufacturer="ПО «Тантал»",
        article_number="С-СО-51Д",
        scale="1:43",
    )
    reused_rows = (await client.get(f"/api/v1/items/{reused['id']}/catalogue-suggestions")).json()[
        "suggestions"
    ]
    assert {row["catalogue_item"]["id"] for row in reused_rows} == {
        str(ids["a11"]),
        str(ids["a12"]),
    }
    assert all(row["strength"] == "possible" for row in reused_rows)
    assert all(row["ambiguous"] is True for row in reused_rows)
    assert all("article_reused" in row["reasons"] for row in reused_rows)

    article_only = await _create_item(
        client,
        headers,
        collection_id,
        name="No model evidence",
        article_number="С-СО-51Д",
    )
    assert (await client.get(f"/api/v1/items/{article_only['id']}/catalogue-suggestions")).json()[
        "suggestions"
    ] == []

    approximate = await _create_item(
        client,
        headers,
        collection_id,
        name="Same model approximately",
        model_manufacturer="Duplicate maker",
        scale="1:43",
    )
    assert (await client.get(f"/api/v1/items/{approximate['id']}/catalogue-suggestions")).json()[
        "suggestions"
    ] == []

    duplicate = await _create_item(
        client,
        headers,
        collection_id,
        name="Same model",
        model_manufacturer="Duplicate maker",
        scale="1:43",
    )
    duplicate_rows = (
        await client.get(f"/api/v1/items/{duplicate['id']}/catalogue-suggestions")
    ).json()["suggestions"]
    assert {row["catalogue_item"]["id"] for row in duplicate_rows} == {
        str(ids["duplicate_one"]),
        str(ids["duplicate_two"]),
    }
    assert all(row["strength"] == "strong" for row in duplicate_rows)
    assert all(row["ambiguous"] is True for row in duplicate_rows)


@pytest.mark.integration
async def test_dismiss_confirm_unlink_are_owner_scoped_and_preserve_personal_data(
    matching_context: tuple[AsyncClient, Database, Settings],
) -> None:
    owner, database, settings = matching_context
    ids = await _seed_matching_catalogue(database)
    owner_headers = await _register_verify_login(
        owner,
        database,
        settings,
        email="matching-owner@example.com",
    )
    collection_id = (await owner.get("/api/v1/collections")).json()[0]["id"]
    personal = await _create_item(
        owner,
        owner_headers,
        collection_id,
        name="Москвич-407",
        model_manufacturer="DeAgostini",
        model_number="1",
        prototype_model="407",
        series="Автолегенды СССР",
        scale="1:43",
        colour="Personal red",
        condition="good",
        description="My description",
        private_notes="My private notes",
    )
    item_id = personal["id"]
    suggestions_url = f"/api/v1/items/{item_id}/catalogue-suggestions"
    first = await owner.get(suggestions_url)
    assert first.status_code == 200
    first_candidate = first.json()["suggestions"][0]
    assert first_candidate["catalogue_item"]["id"] == str(ids["issue"])
    assert first_candidate["catalogue_item"]["manufacturer"] == "DeAgostini"
    assert first_candidate["catalogue_item"]["series"] == "Soviet Autolegends"
    assert first_candidate["strength"] == "strong"
    assert first_candidate["ambiguous"] is False
    assert "exact_series_issue" in first_candidate["reasons"]
    russian = await owner.get(suggestions_url, headers={"X-OMA-Locale": "ru"})
    assert russian.status_code == 200
    russian_candidate = russian.json()["suggestions"][0]["catalogue_item"]
    assert russian_candidate["manufacturer"] == "ДеАгостини"
    assert russian_candidate["series"] == "Автолегенды СССР"

    dismiss = await owner.put(
        f"{suggestions_url}/{ids['issue']}/dismiss",
        headers=owner_headers,
    )
    assert dismiss.status_code == 204
    assert (await owner.get(suggestions_url)).json()["suggestions"] == []
    async with database.sessions.begin() as session:
        assert await session.scalar(select(func.count()).select_from(CatalogueMatchDismissal)) == 1
        await CatalogueMutationService(session).add_alias(ids["issue"], "407 Saloon")
    assert (await owner.get(suggestions_url)).json()["suggestions"][0]["catalogue_item"][
        "id"
    ] == str(ids["issue"])

    linked = await owner.put(
        f"/api/v1/items/{item_id}/catalogue-link",
        headers=owner_headers,
        json={"catalogue_item_id": str(ids["issue"])},
    )
    assert linked.status_code == 200
    repeated = await owner.put(
        f"/api/v1/items/{item_id}/catalogue-link",
        headers=owner_headers,
        json={"catalogue_item_id": str(ids["issue"])},
    )
    assert repeated.status_code == 200
    for key in (
        "name",
        "model_manufacturer",
        "model_number",
        "prototype_model",
        "series",
        "scale",
        "colour",
        "condition",
        "description",
        "private_notes",
    ):
        assert repeated.json()[key] == personal[key]
    linked_suggestions = await owner.get(suggestions_url)
    assert linked_suggestions.json() == {"state": "linked", "suggestions": []}
    assert (
        await owner.put(
            f"{suggestions_url}/{ids['issue']}/dismiss",
            headers=owner_headers,
        )
    ).status_code == 409

    unlinked = await owner.put(
        f"/api/v1/items/{item_id}/catalogue-link",
        headers=owner_headers,
        json={"catalogue_item_id": None},
    )
    assert unlinked.status_code == 200
    assert unlinked.json()["catalogue_item_id"] is None
    assert (await owner.get(suggestions_url)).json()["suggestions"]

    async with AsyncClient(
        transport=ASGITransport(app=create_app(settings=settings, database=database)),
        base_url=ORIGIN,
    ) as foreign:
        foreign_headers = await _register_verify_login(
            foreign,
            database,
            settings,
            email="matching-foreign@example.com",
        )
        assert (await foreign.get(suggestions_url)).status_code == 404
        assert (
            await foreign.put(
                f"{suggestions_url}/{ids['issue']}/dismiss",
                headers=foreign_headers,
            )
        ).status_code == 404
        assert (
            await foreign.put(
                f"/api/v1/items/{item_id}/catalogue-link",
                headers=foreign_headers,
                json={"catalogue_item_id": str(ids["issue"])},
            )
        ).status_code == 404

    missing = await owner.put(
        f"{suggestions_url}/{uuid4()}/dismiss",
        headers=owner_headers,
    )
    assert missing.status_code == 422
    assert missing.json()["detail"]["code"] == "CATALOGUE_MATCH_NOT_AVAILABLE"
    async with database.sessions() as session:
        persisted = await session.get(CollectionItem, UUID(str(item_id)))
        assert persisted is not None and persisted.catalogue_item_id is None
        assert (
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(
                    AuditEvent.action == "item.catalogue_suggestion_dismissed",
                    AuditEvent.target_user_id == persisted.owner_user_id,
                    AuditEvent.resource_id == persisted.id,
                )
            )
            == 1
        )
