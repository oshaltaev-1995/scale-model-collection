"""P3.5 controlled Catalogue duplicate merge acceptance coverage."""

from collections.abc import AsyncIterator
from datetime import date
from decimal import Decimal
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from tests.destructive_safety import isolated_database_url
from tests.integration.test_collections_items import _register_verify_login

from scale_model_collection.catalogue_content_revisions import publish_scope_revision
from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_merges import (
    CatalogueMergeError,
    build_merge_preview,
    execute_catalogue_merge,
)
from scale_model_collection.catalogue_provenance import record_ingestion_assertions
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    AuditEvent,
    CatalogueAlias,
    CatalogueArticleAssignment,
    CatalogueContentRevision,
    CatalogueContribution,
    CatalogueFactAssertion,
    CatalogueIngestionBatch,
    CatalogueItem,
    CatalogueItemSourceLink,
    CatalogueMatchDismissal,
    CatalogueMerge,
    CataloguePriceEvidence,
    CatalogueProductionAssignment,
    CatalogueSource,
    CatalogueSourceRecord,
    CatalogueVariant,
    CollectionItem,
    User,
    WishlistItem,
)
from scale_model_collection.security import utcnow

ORIGIN = "http://testserver"


@pytest.fixture
async def merge_context() -> AsyncIterator[tuple[AsyncClient, AsyncClient, Database, Settings]]:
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
                "catalogue_scales, catalogue_article_codes RESTART IDENTITY CASCADE"
            )
        )
    app = create_app(settings=settings, database=database)
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as normal,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as reviewer,
    ):
        yield normal, reviewer, database, settings
    await database.dispose()


async def _authenticate(
    context: tuple[AsyncClient, AsyncClient, Database, Settings],
) -> tuple[dict[str, str], dict[str, str], UUID, UUID]:
    normal, reviewer, database, settings = context
    normal_headers = await _register_verify_login(
        normal, database, settings, email="collector-merge@example.com"
    )
    reviewer_headers = await _register_verify_login(
        reviewer, database, settings, email="reviewer-merge@example.com"
    )
    async with database.sessions.begin() as session:
        users = {
            user.email: user
            for user in await session.scalars(
                select(User).where(
                    User.email.in_(["collector-merge@example.com", "reviewer-merge@example.com"])
                )
            )
        }
        users["reviewer-merge@example.com"].is_catalogue_reviewer = True
        users["reviewer-merge@example.com"].is_owner_admin = True
        return (
            normal_headers,
            reviewer_headers,
            users["collector-merge@example.com"].id,
            users["reviewer-merge@example.com"].id,
        )


async def _source_record(
    session: AsyncSession,
    *,
    source: CatalogueSource,
    batch: CatalogueIngestionBatch,
    key: str,
    item_id: UUID,
) -> CatalogueSourceRecord:
    record = CatalogueSourceRecord(
        batch_id=batch.id,
        source_id=source.id,
        source_record_key=key,
        identity_kind="opaque",
        identity_stability="stable",
        raw_payload_json={"name": key},
        raw_record_sha256=key.encode().ljust(32, b"0")[:32],
        candidate_json={"name": "Shared model"},
        candidate_sha256=key.encode().ljust(32, b"1")[:32],
        status="applied",
        proposed_action="create",
        target_catalogue_item_id=item_id,
    )
    session.add(record)
    await session.flush()
    session.add(
        CatalogueItemSourceLink(
            source_id=source.id,
            source_record_key=key,
            catalogue_item_id=item_id,
            first_seen_record_id=record.id,
            latest_seen_record_id=record.id,
            last_applied_record_id=record.id,
        )
    )
    return record


async def _seed_duplicate_graph(database: Database) -> dict[str, UUID]:
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.create_manufacturer("Merge Maker")
        other_manufacturer = await mutation.create_manufacturer("Other Maker")
        scale = await mutation.create_scale(43)
        survivor = await mutation.create_item(
            manufacturer_id=manufacturer.id,
            scale_id=scale.id,
            name="Shared model",
            article_number="ARTICLE-SHARED",
            prototype_model="Shared prototype",
        )
        duplicate = await mutation.create_item(
            manufacturer_id=manufacturer.id,
            scale_id=scale.id,
            name="Shared model edition",
            article_number="ARTICLE-SHARED",
            prototype_model="Shared prototype",
        )
        article_only = await mutation.create_item(
            manufacturer_id=manufacturer.id,
            scale_id=scale.id,
            name="Different identity",
            article_number="ARTICLE-SHARED",
            prototype_model="Different prototype",
        )
        incompatible = await mutation.create_item(
            manufacturer_id=other_manufacturer.id,
            scale_id=scale.id,
            name="Shared model",
            prototype_model="Shared prototype",
        )
        await mutation.add_alias(survivor.id, "Shared identity")
        await mutation.add_alias(duplicate.id, "Shared identity")
        await mutation.add_alias(duplicate.id, "Alternate display")

        source = CatalogueSource(
            source_key="tests.catalogue-merge",
            name="Merge source",
            source_type="structured_file",
            adapter_key="tests.merge",
            locale="en",
        )
        session.add(source)
        await session.flush()
        batch = CatalogueIngestionBatch(
            source_id=source.id,
            request_key="tests:merge",
            status="closed",
            parser_version="tests-1",
            snapshot_complete=False,
        )
        session.add(batch)
        await session.flush()
        survivor_record = await _source_record(
            session,
            source=source,
            batch=batch,
            key="survivor",
            item_id=survivor.id,
        )
        duplicate_record = await _source_record(
            session,
            source=source,
            batch=batch,
            key="duplicate",
            item_id=duplicate.id,
        )
        await record_ingestion_assertions(
            session, source_record=survivor_record, catalogue_item=survivor
        )
        await record_ingestion_assertions(
            session, source_record=duplicate_record, catalogue_item=duplicate
        )
        variant = await mutation.create_variant(
            catalogue_item_id=duplicate.id,
            designation="Documented execution",
            execution_type="decoration",
            source_record_id=duplicate_record.id,
            source_fact_key="variant:documented",
        )
        article = await mutation.resolve_or_create_article_code(
            namespace_key="test", display_code="ARTICLE-SHARED"
        )
        assignment = await mutation.create_article_assignment(
            article_code_id=article.id,
            catalogue_item_id=duplicate.id,
            catalogue_variant_id=variant.id,
            source_record_id=duplicate_record.id,
            source_fact_key="article:shared",
        )
        await mutation.create_price_evidence(
            catalogue_item_id=duplicate.id,
            catalogue_variant_id=variant.id,
            article_assignment_id=assignment.id,
            amount=Decimal("3.50"),
            currency_code="SUR",
            raw_price_text="3,50 р.",
            source_record_id=duplicate_record.id,
            source_fact_key="price:3.50",
        )
        await mutation.create_production_assignment(
            catalogue_item_id=duplicate.id,
            catalogue_variant_id=variant.id,
            manufacturer_id=manufacturer.id,
            role="produced_by",
            source_record_id=duplicate_record.id,
            source_fact_key="production:maker",
        )
        return {
            "manufacturer": manufacturer.id,
            "survivor": survivor.id,
            "duplicate": duplicate.id,
            "article_only": article_only.id,
            "incompatible": incompatible.id,
            "survivor_record": survivor_record.id,
            "duplicate_record": duplicate_record.id,
            "variant": variant.id,
            "assignment": assignment.id,
        }


@pytest.mark.integration
async def test_merge_preview_is_reviewer_only_non_mutating_and_requires_identity(
    merge_context: tuple[AsyncClient, AsyncClient, Database, Settings],
) -> None:
    normal, reviewer, database, _settings = merge_context
    normal_headers, reviewer_headers, _normal_id, _reviewer_id = await _authenticate(merge_context)
    ids = await _seed_duplicate_graph(database)
    pair = {
        "survivor_item_id": str(ids["survivor"]),
        "duplicate_item_id": str(ids["duplicate"]),
    }
    execute_payload = {
        **pair,
        "preview_sha256": "0" * 64,
        "reason": "Must be reviewer authorized",
        "confirmed": True,
    }
    assert (
        await AsyncClient(
            transport=ASGITransport(app=create_app(settings=_settings, database=database)),
            base_url=ORIGIN,
        ).post("/api/v1/catalogue-merge-reviews/preview", json=pair)
    ).status_code == 401
    assert (
        await normal.post(
            "/api/v1/catalogue-merge-reviews/preview",
            headers=normal_headers,
            json=pair,
        )
    ).status_code == 403
    assert (
        await AsyncClient(
            transport=ASGITransport(app=create_app(settings=_settings, database=database)),
            base_url=ORIGIN,
        ).post("/api/v1/catalogue-merge-reviews/execute", json=execute_payload)
    ).status_code == 401
    assert (
        await normal.post(
            "/api/v1/catalogue-merge-reviews/execute",
            headers=normal_headers,
            json=execute_payload,
        )
    ).status_code == 403
    assert (
        await reviewer.post("/api/v1/catalogue-merge-reviews/preview", json=pair)
    ).status_code == 403

    candidates = await reviewer.get(f"/api/v1/catalogue-merge-reviews/candidates/{ids['survivor']}")
    assert candidates.status_code == 200
    candidate_ids = {row["item"]["id"] for row in candidates.json()}
    assert str(ids["duplicate"]) in candidate_ids
    assert str(ids["article_only"]) not in candidate_ids
    assert (
        await normal.get(f"/api/v1/catalogue-merge-reviews/candidates/{ids['survivor']}")
    ).status_code == 403
    search = await reviewer.get(
        "/api/v1/catalogue-merge-reviews/search",
        headers=reviewer_headers,
        params={"q": "Shared model"},
    )
    assert search.status_code == 200, search.text
    assert {row["item"]["id"] for row in search.json()} >= {
        str(ids["survivor"]),
        str(ids["duplicate"]),
    }
    assert (
        await normal.get(
            "/api/v1/catalogue-merge-reviews/search",
            headers=normal_headers,
            params={"q": "Shared model"},
        )
    ).status_code == 403

    preview = await reviewer.post(
        "/api/v1/catalogue-merge-reviews/preview",
        headers=reviewer_headers,
        json=pair,
    )
    assert preview.status_code == 200, preview.text
    assert preview.json()["executable"] is True
    assert preview.json()["actions"]["move_variants"] == 1
    assert preview.json()["actions"]["deduplicate_aliases"] == 1
    assert preview.json()["media"]["history_policy"] == "retained_on_original_item_ids"
    assert "storage_key" not in str(preview.json())
    swapped = await reviewer.post(
        "/api/v1/catalogue-merge-reviews/execute",
        headers=reviewer_headers,
        json={
            "survivor_item_id": pair["duplicate_item_id"],
            "duplicate_item_id": pair["survivor_item_id"],
            "preview_sha256": preview.json()["preview_sha256"],
            "reason": "Attempted payload substitution",
            "confirmed": True,
        },
    )
    assert swapped.status_code == 409
    assert swapped.json()["detail"]["code"] == "CATALOGUE_MERGE_PREVIEW_STALE"
    async with database.sessions() as session:
        duplicate = await session.get(CatalogueItem, ids["duplicate"])
        assert duplicate is not None and duplicate.merged_into_id is None

    self_preview = await reviewer.post(
        "/api/v1/catalogue-merge-reviews/preview",
        headers=reviewer_headers,
        json={
            "survivor_item_id": str(ids["survivor"]),
            "duplicate_item_id": str(ids["survivor"]),
        },
    )
    assert self_preview.status_code == 422
    article_only = await reviewer.post(
        "/api/v1/catalogue-merge-reviews/preview",
        headers=reviewer_headers,
        json={
            "survivor_item_id": str(ids["survivor"]),
            "duplicate_item_id": str(ids["article_only"]),
        },
    )
    assert article_only.status_code == 200
    assert article_only.json()["executable"] is False
    assert "insufficient_duplicate_identity" in {
        conflict["code"] for conflict in article_only.json()["conflicts"]
    }
    incompatible = await reviewer.post(
        "/api/v1/catalogue-merge-reviews/preview",
        headers=reviewer_headers,
        json={
            "survivor_item_id": str(ids["survivor"]),
            "duplicate_item_id": str(ids["incompatible"]),
        },
    )
    assert incompatible.json()["executable"] is False
    assert "incompatible_manufacturer" in {
        conflict["code"] for conflict in incompatible.json()["conflicts"]
    }
    async with database.sessions.begin() as session:
        await CatalogueMutationService(session).create_variant(
            catalogue_item_id=ids["survivor"],
            designation="Documented execution",
            execution_type="decoration",
            source_record_id=ids["survivor_record"],
            source_fact_key="variant:survivor-collision",
        )
    variant_conflict = await reviewer.post(
        "/api/v1/catalogue-merge-reviews/preview",
        headers=reviewer_headers,
        json=pair,
    )
    assert variant_conflict.json()["executable"] is False
    assert "ambiguous_variant_collision" in {
        conflict["code"] for conflict in variant_conflict.json()["conflicts"]
    }


@pytest.mark.integration
async def test_r1c_site_admin_can_preview_but_only_owner_can_execute_merge(
    merge_context: tuple[AsyncClient, AsyncClient, Database, Settings],
) -> None:
    _normal, reviewer, database, _settings = merge_context
    _normal_headers, reviewer_headers, _normal_id, reviewer_id = await _authenticate(merge_context)
    ids = await _seed_duplicate_graph(database)
    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = False
        reviewer_user.is_site_admin = True

    pair = {
        "survivor_item_id": str(ids["survivor"]),
        "duplicate_item_id": str(ids["duplicate"]),
    }
    preview = await reviewer.post(
        "/api/v1/catalogue-merge-reviews/preview", headers=reviewer_headers, json=pair
    )
    assert preview.status_code == 200 and preview.json()["executable"] is True
    denied = await reviewer.post(
        "/api/v1/catalogue-merge-reviews/execute",
        headers=reviewer_headers,
        json={
            **pair,
            "preview_sha256": preview.json()["preview_sha256"],
            "reason": "A delegated site administrator may inspect but not mutate the canonical graph.",
            "confirmed": True,
        },
    )
    assert denied.status_code == 403
    async with database.sessions() as session:
        duplicate = await session.get(CatalogueItem, ids["duplicate"])
        assert duplicate is not None and duplicate.merged_into_id is None
        assert await session.scalar(select(func.count()).select_from(CatalogueMerge)) == 0


@pytest.mark.integration
async def test_merge_rewires_active_graph_preserves_private_and_historical_data(
    merge_context: tuple[AsyncClient, AsyncClient, Database, Settings],
) -> None:
    normal, reviewer, database, _settings = merge_context
    normal_headers, reviewer_headers, normal_id, reviewer_id = await _authenticate(merge_context)
    ids = await _seed_duplicate_graph(database)
    collection_id = UUID((await normal.get("/api/v1/collections")).json()[0]["id"])
    physical = await normal.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=normal_headers,
        json={"name": "Private physical copy"},
    )
    physical_id = UUID(physical.json()["id"])
    update_response = await normal.patch(
        f"/api/v1/items/{physical_id}",
        headers=normal_headers,
        json={
            "description": "Personal description",
            "private_notes": "Private note",
            "condition": "excellent",
            "colour": "Personal blue",
            "production_date": {
                "start": "1985-01-01",
                "end": "1985-12-31",
                "precision": "year",
                "display_text": "1985",
            },
        },
    )
    assert update_response.status_code == 200, update_response.text
    linked = await normal.put(
        f"/api/v1/items/{physical_id}/catalogue-link",
        headers=normal_headers,
        json={"catalogue_item_id": str(ids["duplicate"])},
    )
    assert linked.status_code == 200

    unlinked = await normal.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=normal_headers,
        json={"name": "Shared model", "model_manufacturer": "Merge Maker", "scale": "1:43"},
    )
    unlinked_id = UUID(unlinked.json()["id"])
    async with database.sessions.begin() as session:
        survivor_wish = WishlistItem(
            user_id=normal_id,
            catalogue_item_id=ids["survivor"],
            name="Survivor wishlist history",
        )
        duplicate_wish = WishlistItem(
            user_id=normal_id,
            catalogue_item_id=ids["duplicate"],
            name="Duplicate wishlist history",
        )
        session.add_all([survivor_wish, duplicate_wish])
        await session.flush()
        survivor_wish_id = survivor_wish.id
        duplicate_wish_id = duplicate_wish.id
        initial_revision = await publish_scope_revision(
            session, "manufacturer", str(ids["manufacturer"]), reviewer_id
        )
        assert initial_revision is not None and initial_revision.item_count == 3
        session.add(
            CatalogueMatchDismissal(
                owner_user_id=normal_id,
                collection_item_id=unlinked_id,
                catalogue_item_id=ids["duplicate"],
                candidate_sha256=b"d" * 32,
            )
        )
        pending = CatalogueContribution(
            contributor_user_id=normal_id,
            contribution_type="correction",
            target_catalogue_item_id=ids["duplicate"],
            proposed_payload_json={"name": "Pending correction"},
            target_snapshot_json={"name": "Shared model"},
            explanation="Must be reconsidered after merge",
            status="pending",
        )
        historical = CatalogueContribution(
            contributor_user_id=normal_id,
            contribution_type="missing_item",
            proposed_payload_json={
                "manufacturer_name": "Merge Maker",
                "name": "Shared model",
            },
            explanation="Historical approved proposal",
            status="approved",
            reviewer_user_id=reviewer_id,
            reviewed_at=utcnow(),
            resulting_catalogue_item_id=ids["duplicate"],
        )
        session.add_all([pending, historical])

    pair = {
        "survivor_item_id": str(ids["survivor"]),
        "duplicate_item_id": str(ids["duplicate"]),
    }
    preview = await reviewer.post(
        "/api/v1/catalogue-merge-reviews/preview",
        headers=reviewer_headers,
        json=pair,
    )
    body = preview.json()
    assert body["affected"]["collection_items"] == 1
    assert body["affected"]["wishlist_items"] == 1
    assert body["actions"]["rewire_wishlist_items"] == 1
    assert body["affected"]["pending_contributions"] == 1
    executed = await reviewer.post(
        "/api/v1/catalogue-merge-reviews/execute",
        headers=reviewer_headers,
        json={
            **pair,
            "preview_sha256": body["preview_sha256"],
            "reason": "Independent source evidence confirms one factory identity.",
            "confirmed": True,
        },
    )
    assert executed.status_code == 200, executed.text
    result = executed.json()
    assert result["already_merged"] is False
    assert result["canonical_survivor_id"] == str(ids["survivor"])

    repeated = await reviewer.post(
        "/api/v1/catalogue-merge-reviews/execute",
        headers=reviewer_headers,
        json={
            **pair,
            "preview_sha256": body["preview_sha256"],
            "reason": "Independent source evidence confirms one factory identity.",
            "confirmed": True,
        },
    )
    assert repeated.status_code == 200
    assert repeated.json()["already_merged"] is True
    assert repeated.json()["merge_id"] == result["merge_id"]

    async with database.sessions() as session:
        duplicate = await session.get(CatalogueItem, ids["duplicate"])
        assert duplicate is not None and duplicate.merged_into_id == ids["survivor"]
        personal = await session.get(CollectionItem, physical_id)
        assert personal is not None
        assert personal.catalogue_item_id == ids["survivor"]
        assert personal.name == "Private physical copy"
        assert personal.description == "Personal description"
        assert personal.private_notes == "Private note"
        assert personal.condition == "excellent"
        assert personal.colour == "Personal blue"
        assert personal.production_start == date(1985, 1, 1)
        wishes = {
            row.id: row
            for row in await session.scalars(
                select(WishlistItem).where(
                    WishlistItem.id.in_([survivor_wish_id, duplicate_wish_id])
                )
            )
        }
        assert wishes[survivor_wish_id].catalogue_item_id == ids["survivor"]
        assert wishes[survivor_wish_id].dismissed_at is None
        assert wishes[duplicate_wish_id].catalogue_item_id == ids["survivor"]
        assert wishes[duplicate_wish_id].dismissed_at is not None
        current_revision = await session.scalar(
            select(CatalogueContentRevision).where(
                CatalogueContentRevision.scope_kind == "manufacturer",
                CatalogueContentRevision.scope_key == str(ids["manufacturer"]),
                CatalogueContentRevision.status == "published",
            )
        )
        assert current_revision is not None
        assert current_revision.revision_number == 2
        assert current_revision.item_count == 2
        assert await session.scalar(select(func.count(CatalogueMerge.id))) == 1
        assert (
            await session.scalar(
                select(func.count(CatalogueItemSourceLink.id)).where(
                    CatalogueItemSourceLink.catalogue_item_id == ids["survivor"]
                )
            )
            == 2
        )
        fact_assertions = list(
            await session.scalars(
                select(CatalogueFactAssertion).order_by(CatalogueFactAssertion.id)
            )
        )
        assert len(fact_assertions) == 2
        assert {row.catalogue_item_id for row in fact_assertions} == {ids["survivor"]}
        assert {row.original_catalogue_item_id for row in fact_assertions} == {
            ids["survivor"],
            ids["duplicate"],
        }
        assert (
            await session.scalar(
                select(func.count(CatalogueAlias.id)).where(
                    CatalogueAlias.catalogue_item_id == ids["survivor"]
                )
            )
            == 2
        )
        assert "Shared model edition" not in set(
            await session.scalars(
                select(CatalogueAlias.value).where(
                    CatalogueAlias.catalogue_item_id == ids["survivor"]
                )
            )
        )
        assert (
            await session.scalar(
                select(CatalogueVariant.catalogue_item_id).where(
                    CatalogueVariant.id == ids["variant"]
                )
            )
            == ids["survivor"]
        )
        assert (
            await session.scalar(
                select(CatalogueArticleAssignment.catalogue_item_id).where(
                    CatalogueArticleAssignment.id == ids["assignment"]
                )
            )
            == ids["survivor"]
        )
        assert await session.scalar(select(func.count(CataloguePriceEvidence.id))) == 1
        assert await session.scalar(select(func.count(CatalogueProductionAssignment.id))) == 1
        assert (
            await session.scalar(
                select(func.count(CatalogueMatchDismissal.id)).where(
                    CatalogueMatchDismissal.catalogue_item_id == ids["duplicate"]
                )
            )
            == 0
        )
        contributions = list(
            await session.scalars(
                select(CatalogueContribution).order_by(CatalogueContribution.created_at)
            )
        )
        assert any(
            row.status == "pending" and row.target_catalogue_item_id == ids["duplicate"]
            for row in contributions
        )
        assert any(
            row.status == "approved" and row.resulting_catalogue_item_id == ids["duplicate"]
            for row in contributions
        )
        assert (
            await session.scalar(
                select(func.count(AuditEvent.id)).where(
                    AuditEvent.action == "catalogue.items_merged",
                    AuditEvent.resource_id == UUID(result["merge_id"]),
                )
            )
            == 1
        )

    search = await normal.get("/api/v1/catalogue/items", params={"q": "Shared model"})
    search_ids = {row["id"] for row in search.json()["items"]}
    assert str(ids["survivor"]) in search_ids
    assert str(ids["duplicate"]) not in search_ids
    tombstone = await normal.get(f"/api/v1/catalogue/items/{ids['duplicate']}")
    assert tombstone.status_code == 200
    assert tombstone.json()["merged_into_id"] == str(ids["survivor"])
    suggestions = await normal.get(f"/api/v1/items/{unlinked_id}/catalogue-suggestions")
    suggestion_ids = {row["catalogue_item"]["id"] for row in suggestions.json()["suggestions"]}
    assert str(ids["survivor"]) in suggestion_ids
    assert str(ids["duplicate"]) not in suggestion_ids
    relink_old_id = await normal.put(
        f"/api/v1/items/{unlinked_id}/catalogue-link",
        headers=normal_headers,
        json={"catalogue_item_id": str(ids["duplicate"])},
    )
    assert relink_old_id.json()["catalogue_item_id"] == str(ids["survivor"])

    pending_id = next(
        row.id
        for row in contributions
        if row.status == "pending" and row.target_catalogue_item_id == ids["duplicate"]
    )
    blocked_pending = await reviewer.post(
        f"/api/v1/catalogue-contribution-reviews/{pending_id}/approve",
        headers=reviewer_headers,
        json={},
    )
    assert blocked_pending.status_code == 409
    assert blocked_pending.json()["detail"]["code"] == "CATALOGUE_CONTRIBUTION_TARGET_MERGED"


@pytest.mark.integration
async def test_stale_preview_chain_flattening_and_transaction_rollback(
    merge_context: tuple[AsyncClient, AsyncClient, Database, Settings],
) -> None:
    _normal, _reviewer, database, _settings = merge_context
    _normal_headers, _reviewer_headers, _normal_id, reviewer_id = await _authenticate(merge_context)
    ids = await _seed_duplicate_graph(database)
    async with database.sessions.begin() as session:
        plan = await build_merge_preview(
            session,
            survivor_item_id=ids["survivor"],
            duplicate_item_id=ids["duplicate"],
        )
    async with database.sessions.begin() as session:
        await CatalogueMutationService(session).add_alias(ids["duplicate"], "Changed after preview")
    async with database.sessions.begin() as session:
        with pytest.raises(CatalogueMergeError, match="CATALOGUE_MERGE_PREVIEW_STALE"):
            await execute_catalogue_merge(
                session,
                survivor_item_id=ids["survivor"],
                duplicate_item_id=ids["duplicate"],
                reviewer_user_id=reviewer_id,
                reason="Stale plan must fail",
                expected_preview_sha256=plan.preview_sha256,
            )
    async with database.sessions() as session:
        duplicate = await session.get(CatalogueItem, ids["duplicate"])
        assert duplicate is not None and duplicate.merged_into_id is None

    async with database.sessions() as session:
        fresh = await build_merge_preview(
            session,
            survivor_item_id=ids["survivor"],
            duplicate_item_id=ids["duplicate"],
        )
    with pytest.raises(RuntimeError, match="induced rollback"):
        async with database.sessions.begin() as session:
            await execute_catalogue_merge(
                session,
                survivor_item_id=ids["survivor"],
                duplicate_item_id=ids["duplicate"],
                reviewer_user_id=reviewer_id,
                reason="Rollback proof",
                expected_preview_sha256=fresh.preview_sha256,
            )
            raise RuntimeError("induced rollback")
    async with database.sessions() as session:
        duplicate = await session.get(CatalogueItem, ids["duplicate"])
        assert duplicate is not None and duplicate.merged_into_id is None
        assert await session.scalar(select(func.count(CatalogueMerge.id))) == 0

    async with database.sessions.begin() as session:
        current = await build_merge_preview(
            session,
            survivor_item_id=ids["survivor"],
            duplicate_item_id=ids["duplicate"],
        )
        await execute_catalogue_merge(
            session,
            survivor_item_id=ids["survivor"],
            duplicate_item_id=ids["duplicate"],
            reviewer_user_id=reviewer_id,
            reason="First merge",
            expected_preview_sha256=current.preview_sha256,
        )
    async with database.sessions.begin() as session:
        service = CatalogueMutationService(session)
        final_survivor = await service.create_item(
            manufacturer_id=ids["manufacturer"],
            name="Shared model",
            prototype_model="Shared prototype",
        )
        chain_plan = await build_merge_preview(
            session,
            survivor_item_id=final_survivor.id,
            duplicate_item_id=ids["survivor"],
        )
        await execute_catalogue_merge(
            session,
            survivor_item_id=final_survivor.id,
            duplicate_item_id=ids["survivor"],
            reviewer_user_id=reviewer_id,
            reason="Flatten canonical chain",
            expected_preview_sha256=chain_plan.preview_sha256,
        )
        original_duplicate = await session.get(CatalogueItem, ids["duplicate"])
        assert original_duplicate is not None
        assert original_duplicate.merged_into_id == final_survivor.id
        with pytest.raises(CatalogueMergeError, match="CATALOGUE_MERGE_ITEM_ALREADY_MERGED"):
            await build_merge_preview(
                session,
                survivor_item_id=ids["duplicate"],
                duplicate_item_id=final_survivor.id,
            )
