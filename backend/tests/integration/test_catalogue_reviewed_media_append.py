"""Exact source-key media append to122 reviewed existing Items, no canonical updates."""

import hashlib
from io import BytesIO
from uuid import UUID, uuid4

import pytest
from PIL import Image
from sqlalchemy import delete, func, select, text, update
from tests.integration.test_catalogue_media import _approve_candidate, _authenticate, _submit
from tests.integration.test_catalogue_records_append import row as source_row
from tests.integration.test_catalogue_records_append import source_batch
from tests.integration.test_p2_3a_migration import _alembic
from tests.integration.test_private_media import MemoryStorage
from tests.schema_head import EXPECTED_RELEASE_SCHEMA_HEAD

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_ingestion import (
    apply_catalogue_record,
    approve_catalogue_record,
)
from scale_model_collection.catalogue_media_review import (
    item_facts_fingerprint,
    item_publication_readiness,
    public_rows_from_cohort_publications,
    publish_item,
    select_item_media,
    set_item_decision,
)
from scale_model_collection.catalogue_reviewed_media_append import (
    AUDIT_ACTION,
    AUTOBAHN_ID,
    BAUER_ID,
    CARARAMA_ID,
    MEDIA_TABLE_ORDER,
    OLD_TECH_ITEM_IDS,
    TECHNOPARK_ID,
    ReviewedMediaAppendBundle,
    ReviewedMediaItem,
    ReviewedMediaScope,
    ReviewedTaxonomyDependency,
    apply_reviewed_media_append,
    canonical_item_row_sha256,
    preview_reviewed_media_append,
)
from scale_model_collection.catalogue_reviewed_media_append_export import (
    export_reviewed_media_append,
)
from scale_model_collection.catalogue_selective_append import (
    SelectiveAppendError,
    _protected_hashes,
    _reflect,
)
from scale_model_collection.models import (
    AuditEvent,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueSeries,
    Collection,
    CollectionItem,
)

pytest_plugins = ("tests.integration.test_catalogue_media",)


async def publish_fixture(context, item_id, colour, owner, headers, reviewer_headers):
    collector, reviewer, db, settings, storage = context
    body = BytesIO()
    Image.new("RGB", (1536, 1024), colour).save(body, format="JPEG")
    media = await _submit(
        collector,
        db,
        settings,
        storage,
        headers,
        item_id,
        body.getvalue(),
        rights={
            "rights_basis": "generated",
            "rights_confirmed": True,
            "evidence_note": "Synthetic owned test illustration, exact colour and body.",
        },
        content_kind="prototype_illustration",
        prototype_granularity="exact_modification",
    )
    await _approve_candidate(reviewer, reviewer_headers, media)
    async with db.sessions.begin() as s:
        selection = await select_item_media(
            s, item_id=item_id, media_id=UUID(media["id"]), selected_by_user_id=owner
        )
        item = await s.get(CatalogueItem, item_id)
        await set_item_decision(
            s,
            item_id=item_id,
            expected_fingerprint=selection.selection_fingerprint,
            expected_item_lock_version=item.lock_version,
            decision="suitable",
            comment="Exact synthetic reviewed image",
            reviewer_user_id=owner,
            decision_source="owner",
        )
        ready = await item_publication_readiness(s, item_id)
        await publish_item(
            s,
            item_id=item_id,
            expected_readiness_fingerprint=ready.publication_fingerprint,
            publisher_user_id=owner,
        )
    return UUID(media["id"]), hashlib.sha256(body.getvalue()).hexdigest()


async def prepare(context, *, keep_source=False):
    _collector, _reviewer, db, _settings, storage = context
    headers, reviewer_headers, _collector_id, owner = await _authenticate(context)
    async with db.sessions.begin() as s:
        s.add_all(
            [
                CatalogueManufacturer(
                    id=TECHNOPARK_ID, name="Technopark", normalized_name="technopark"
                ),
                CatalogueManufacturer(id=BAUER_ID, name="Bauer", normalized_name="bauer"),
            ]
        )
        await s.flush()
        s.add_all(
            [
                CatalogueSeries(
                    id=AUTOBAHN_ID,
                    manufacturer_id=BAUER_ID,
                    name="Autobahn",
                    normalized_name="autobahn",
                ),
                CatalogueSeries(
                    id=CARARAMA_ID,
                    manufacturer_id=BAUER_ID,
                    name="Cararama",
                    normalized_name="cararama",
                ),
            ]
        )
        await s.flush()
        for old_id in OLD_TECH_ITEM_IDS:
            s.add(
                CatalogueItem(
                    id=old_id,
                    manufacturer_id=TECHNOPARK_ID,
                    name="Existing illustrated " + str(old_id),
                    normalized_name="existing " + str(old_id),
                )
            )
        collection = await s.scalar(select(Collection).where(Collection.owner_user_id == owner))
        s.add(
            CollectionItem(
                owner_user_id=owner,
                collection_id=collection.id,
                name="Private preserved collectible",
                private_notes="Never part of the transfer",
            )
        )
        mutation = CatalogueMutationService(s)
        items = []
        for maker, count in [(TECHNOPARK_ID, 57), (BAUER_ID, 65)]:
            for i in range(count):
                series = None if maker == TECHNOPARK_ID else AUTOBAHN_ID if i < 42 else CARARAMA_ID
                # NULL and repeated articles are deliberate: source identity,
                # not a SKU uniqueness assumption, controls the image target.
                item = await mutation.create_item(
                    manufacturer_id=maker,
                    series_id=series,
                    name=f"Reviewed release {maker} {i}",
                    article_number="SAME-OBSERVED-CODE" if maker == TECHNOPARK_ID else None,
                    colour_name="black",
                )
                items.append((item.id, maker, i, series))
    source_records = {}
    for maker in [TECHNOPARK_ID, BAUER_ID]:
        values = [
            source_row(
                ("technopark:" if maker == TECHNOPARK_ID else "bauer:") + f"fixture-{i}",
                manufacturer="Technopark" if maker == TECHNOPARK_ID else "Bauer",
                name=f"Reviewed release {maker} {i}",
                series=None
                if series is None
                else "Autobahn"
                if series == AUTOBAHN_ID
                else "Cararama",
                article_number="SAME-OBSERVED-CODE" if maker == TECHNOPARK_ID else None,
                colour_name="black",
            )
            for item_id, m, i, series in items
            if m == maker
        ]
        sid, records = await source_batch(db, maker, values)
        for item_id, m, i, _series in items:
            if m != maker:
                continue
            key = ("technopark:" if maker == TECHNOPARK_ID else "bauer:") + f"fixture-{i}"
            record = records[key]
            async with db.sessions.begin() as s:
                await approve_catalogue_record(
                    s,
                    record_id=record.id,
                    action="link",
                    target_catalogue_item_id=item_id,
                    operator_ref="synthetic-test-owner",
                )
            await apply_catalogue_record(
                db.sessions,
                record_id=record.id,
                expected_candidate_hash=record.candidate_sha256,
                operator_ref="synthetic-test-owner",
            )
            source_records[item_id] = (record, sid, key)
    old_public = {}
    for old_id in OLD_TECH_ITEM_IDS:
        old_public[old_id] = await publish_fixture(
            context, old_id, "red", owner, headers, reviewer_headers
        )
    selected = [items[0][0], next(item_id for item_id, m, _i, _s in items if m == BAUER_ID)]
    expected = {}
    for item_id in selected:
        _mid, expected[item_id] = await publish_fixture(
            context, item_id, "black", owner, headers, reviewer_headers
        )
    async with db.sessions.begin() as s:
        await s.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        metadata = await _reflect(s, [])
        table = metadata.tables["catalogue_items"]
        rows = (
            (await s.execute(select(table).where(table.c.id.in_([r[0] for r in items]))))
            .mappings()
            .all()
        )
        by_id = {r["id"]: r for r in rows}
        dependencies = []
        for item_id, maker, _i, _series in items:
            r = by_id[item_id]
            record, sid, key = source_records[item_id]
            from types import SimpleNamespace

            dependencies.append(
                ReviewedMediaItem(
                    item_id=item_id,
                    manufacturer_id=maker,
                    source_record_id=record.id,
                    source_id=sid,
                    source_record_key=key,
                    candidate_sha256=record.candidate_sha256.hex(),
                    expected_lock_version=r["lock_version"],
                    expected_item_facts_sha256=item_facts_fingerprint(
                        SimpleNamespace(**dict(r))
                    ).hex(),
                    expected_source_item_row_sha256=canonical_item_row_sha256(r),
                    expected_target_item_row_sha256=canonical_item_row_sha256(r),
                )
            )
        taxonomy = []
        target_maker = None
        for name, ids in [
            ("catalogue_manufacturers", [TECHNOPARK_ID, BAUER_ID]),
            ("catalogue_series", [AUTOBAHN_ID, CARARAMA_ID]),
        ]:
            table = metadata.tables[name]
            for r in (await s.execute(select(table).where(table.c.id.in_(ids)))).mappings():
                target = dict(r)
                if r["id"] == TECHNOPARK_ID:
                    target.update(name="Технопарк", normalized_name="технопарк")
                    target_maker = target
                taxonomy.append(
                    ReviewedTaxonomyDependency(
                        table=name,
                        id=r["id"],
                        expected_source_row_sha256=canonical_item_row_sha256(r),
                        expected_target_row_sha256=canonical_item_row_sha256(target),
                    )
                )
        scope = ReviewedMediaScope(
            schema_version="technopark-bauer-media-append-v1",
            source_revision=EXPECTED_RELEASE_SCHEMA_HEAD,
            target_revision=EXPECTED_RELEASE_SCHEMA_HEAD,
            records_root_review_sha256="a" * 64,
            records_scope_sha256="b" * 64,
            root_review_sha256="c" * 64,
            catalogue_items=dependencies,
            taxonomy=taxonomy,
            target_item_ids=selected,
            accepted_master_sha256_by_item=expected,
            preserved_public_media=[
                {"item_id": iid, "media_id": mid, "content_sha256": digest}
                for iid, (mid, digest) in old_public.items()
            ],
        )
        bundle, assets = await export_reviewed_media_append(
            s, scope=scope, preserved_source_media_by_item=old_public, storage=storage
        )
    if keep_source:
        return bundle, assets, owner, selected, old_public, storage, scope
    async with db.sessions.begin() as s:
        metadata = await _reflect(s, [])
        for name in reversed(MEDIA_TABLE_ORDER):
            table = metadata.tables[name]
            await s.execute(
                delete(table).where(table.c.id.in_([UUID(r["id"]) for r in bundle.rows[name]]))
            )
        table = metadata.tables["catalogue_manufacturers"]
        await s.execute(
            update(table)
            .where(table.c.id == TECHNOPARK_ID)
            .values(
                name="Технопарк", normalized_name="технопарк", updated_at=target_maker["updated_at"]
            )
        )
    target = MemoryStorage()
    new_keys = {obj.key for obj in bundle.objects}
    target.objects.update(
        {key: body for key, body in storage.objects.items() if key not in new_keys}
    )
    return bundle, assets, owner, selected, old_public, target, scope


async def planned(db, bundle, owner):
    async with db.sessions.begin() as s:
        await s.execute(text("SET TRANSACTION READ ONLY"))
        return await preview_reviewed_media_append(s, bundle, owner_id=owner)


async def hashes(db, bundle):
    async with db.sessions.begin() as s:
        await s.execute(text("SET TRANSACTION READ ONLY"))
        return await _protected_hashes(s, await _reflect(s, []), bundle)


async def apply(db, bundle, assets, owner, storage, path, plan):
    async with db.sessions.begin() as s:
        return await apply_reviewed_media_append(
            s,
            bundle,
            owner_id=owner,
            expected_plan_sha256=plan.plan_sha256,
            storage=storage,
            assets=assets,
            journal_path=path,
            target_identity={
                "environment": "test",
                "database": "smc_reviewed_catalogue_media_test",
                "bucket": "reviewed-media-test",
            },
        )


@pytest.mark.integration
async def test_exact122_source_keys_optional_articles_and_old_images_preserved(
    catalogue_media_context, tmp_path
):
    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, selected, old, storage, _scope = await prepare(catalogue_media_context)
    assert len(bundle.catalogue_items) == 122 and len(bundle.items) == 2
    before = await hashes(db, bundle)
    objects = dict(storage.objects)
    plan = await planned(db, bundle, owner)
    await apply(db, bundle, assets, owner, storage, tmp_path / "new.jsonl", plan)
    assert await hashes(db, bundle) == before
    assert all(storage.objects[k] == v for k, v in objects.items())
    async with db.sessions() as s:
        public = await public_rows_from_cohort_publications(
            s, list(selected) + list(old), derivative_kind="detail"
        )
        assert len(public) == 4 and all(
            public[item][0].id == values[0] for item, values in old.items()
        )
        assert (
            await s.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(AuditEvent.action == AUDIT_ACTION)
            )
            == 1
        )
    await apply(db, bundle, assets, owner, storage, tmp_path / "unused.jsonl", plan)
    assert not (tmp_path / "unused.jsonl").exists() and await hashes(db, bundle) == before


@pytest.mark.integration
async def test_exact_reviewed_scope_and_image_master_checksums_fail_closed(catalogue_media_context):
    bundle, _assets, _owner, _targets, _old, _storage, _scope = await prepare(
        catalogue_media_context
    )
    changes = []
    data = bundle.model_dump(mode="json")
    data["target_item_ids"][0] = str(next(iter(OLD_TECH_ITEM_IDS)))
    changes.append(data)
    data = bundle.model_dump(mode="json")
    data["catalogue_items"][0]["source_record_key"] = data["catalogue_items"][1][
        "source_record_key"
    ]
    changes.append(data)
    data = bundle.model_dump(mode="json")
    data["catalogue_items"][0]["manufacturer_id"] = str(BAUER_ID)
    changes.append(data)
    data = bundle.model_dump(mode="json")
    data["accepted_master_sha256_by_item"][str(bundle.target_item_ids[0])] = "0" * 64
    changes.append(data)
    data = bundle.model_dump(mode="json")
    data["preserved_public_media"].pop()
    changes.append(data)
    for value in changes:
        with pytest.raises(ValueError):
            ReviewedMediaAppendBundle.model_validate(value)


@pytest.mark.integration
async def test_target_nonempty_graph_and_wrong_source_record_rejected(catalogue_media_context):
    _, _, db, settings, storage = catalogue_media_context
    bundle, _assets, owner, targets, _old, _target_storage, _scope = await prepare(
        catalogue_media_context
    )
    from scale_model_collection.models import CatalogueSourceRecord

    async with db.sessions.begin() as s:
        await s.execute(
            update(CatalogueSourceRecord)
            .where(CatalogueSourceRecord.id == bundle.catalogue_items[0].source_record_id)
            .values(reviewed_candidate_sha256=b"x" * 32)
        )
    with pytest.raises(SelectiveAppendError, match="SOURCE_IDENTITY_CHANGED"):
        await planned(db, bundle, owner)
    async with db.sessions.begin() as s:
        await s.execute(
            update(CatalogueSourceRecord)
            .where(CatalogueSourceRecord.id == bundle.catalogue_items[0].source_record_id)
            .values(
                reviewed_candidate_sha256=bytes.fromhex(bundle.catalogue_items[0].candidate_sha256)
            )
        )
    collector = catalogue_media_context[0]
    headers = {
        "Origin": "http://testserver",
        settings.csrf_header_name: collector.cookies[settings.csrf_cookie_name],
    }
    response = await collector.post(
        f"/api/v1/catalogue/media/items/{targets[0]}/upload-intent",
        headers=headers,
        json={
            "filename": "pending.jpg",
            "media_type": "image/jpeg",
            "content_kind": "prototype_illustration",
            "prototype_granularity": "base_vehicle",
        },
    )
    assert response.status_code == 201
    with pytest.raises(SelectiveAppendError, match="TARGET_OCCUPIED"):
        await planned(db, bundle, owner)


@pytest.mark.integration
async def test_rights_review_and_current_public_checkpoint_are_recomputed(catalogue_media_context):
    _, _, db, _, _ = catalogue_media_context
    bundle, _assets, owner, *_ = await prepare(catalogue_media_context)
    before = await hashes(db, bundle)
    for field, value in [("evidence_note", None), ("review_fingerprint", {"hex": "0" * 64})]:
        data = bundle.model_dump(mode="json")
        data["rows"]["catalogue_media"][0][field] = value
        bad = ReviewedMediaAppendBundle.model_validate(data)
        with pytest.raises(SelectiveAppendError, match="REVIEW_OR_RIGHTS_STALE"):
            await planned(db, bad, owner)
    assert await hashes(db, bundle) == before


@pytest.mark.integration
async def test_stale_checkpoint_transaction_rolls_back_without_storage_writes(
    catalogue_media_context, tmp_path
):
    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, _targets, _old, storage, _scope = await prepare(catalogue_media_context)
    data = bundle.model_dump(mode="json")
    data["rows"]["catalogue_item_media_decisions"][0]["selection_fingerprint"] = {"hex": "0" * 64}
    bad = ReviewedMediaAppendBundle.model_validate(data)
    plan = await planned(db, bad, owner)
    before = await hashes(db, bad)
    objects = dict(storage.objects)
    with pytest.raises(SelectiveAppendError, match="PUBLIC_CHECKPOINT_NOT_CURRENT"):
        await apply(db, bad, assets, owner, storage, tmp_path / "never.jsonl", plan)
    assert (
        await hashes(db, bad) == before
        and storage.objects == objects
        and not (tmp_path / "never.jsonl").exists()
    )


@pytest.mark.integration
async def test_private_or_unselected_canonical_change_requires_replan(
    catalogue_media_context, tmp_path
):
    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, _targets, _old, storage, _scope = await prepare(catalogue_media_context)
    plan = await planned(db, bundle, owner)
    async with db.sessions.begin() as s:
        await s.execute(
            update(CollectionItem).values(private_notes="Legitimate concurrent private edit")
        )
    before = await hashes(db, bundle)
    with pytest.raises(SelectiveAppendError, match="PLAN_CHANGED"):
        await apply(db, bundle, assets, owner, storage, tmp_path / "never.jsonl", plan)
    assert await hashes(db, bundle) == before
    unselected = next(i for i in bundle.catalogue_items if i.item_id not in bundle.target_item_ids)
    async with db.sessions.begin() as s:
        await s.execute(
            update(CatalogueItem)
            .where(CatalogueItem.id == unselected.item_id)
            .values(description_en="New canonical edit after review")
        )
    with pytest.raises(SelectiveAppendError, match="EXISTING_ITEM_CHANGED"):
        await planned(db, bundle, owner)


@pytest.mark.integration
@pytest.mark.parametrize("equal", [True, False])
async def test_any_destination_object_blocks_install_even_equal(
    catalogue_media_context, tmp_path, equal
):
    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, _targets, _old, storage, _scope = await prepare(catalogue_media_context)
    plan = await planned(db, bundle, owner)
    obj = bundle.objects[-1]
    storage.objects[obj.key] = assets[obj.asset_path] if equal else b"old protected object"
    before = await hashes(db, bundle)
    objects = dict(storage.objects)
    with pytest.raises(SelectiveAppendError, match="RESERVED_OBJECT_ALREADY_EXISTS"):
        await apply(db, bundle, assets, owner, storage, tmp_path / "never.jsonl", plan)
    assert (
        await hashes(db, bundle) == before
        and storage.objects == objects
        and not (tmp_path / "never.jsonl").exists()
    )


@pytest.mark.integration
async def test_real_current_schema_to_0080_preserves_existing124_and_old_images(
    catalogue_media_migration_context, tmp_path
):
    _, _, db, settings, _ = catalogue_media_migration_context
    database_url = settings.database_url.get_secret_value()
    bundle, assets, owner, targets, old, storage, _scope = await prepare(
        catalogue_media_migration_context
    )
    await db.dispose()
    try:
        downgraded = await _alembic(database_url, "downgrade", "20261117_0080")
        assert downgraded.returncode == 0, downgraded.stderr
        data = bundle.model_dump(mode="json")
        data["target_revision"] = "20261117_0080"
        async with db.sessions() as s:
            metadata = await _reflect(s, [])
            for dependency in data["taxonomy"]:
                table = metadata.tables[dependency["table"]]
                value = (
                    (await s.execute(select(table).where(table.c.id == UUID(dependency["id"]))))
                    .mappings()
                    .one()
                )
                dependency["expected_target_row_sha256"] = canonical_item_row_sha256(value)
        projected = ReviewedMediaAppendBundle.model_validate(data)
        before = await hashes(db, projected)
        plan = await planned(db, projected, owner)
        await apply(db, projected, assets, owner, storage, tmp_path / "0080.jsonl", plan)
        assert await hashes(db, projected) == before
        async with db.sessions() as s:
            public = await public_rows_from_cohort_publications(
                s, list(targets) + list(old), derivative_kind="detail"
            )
            assert len(public) == 4
    finally:
        await db.dispose()
        restored = await _alembic(database_url, "upgrade", "head")
        assert restored.returncode == 0, restored.stderr


@pytest.mark.integration
async def test_source_full_row_projection_and_source_public_map_are_separate(
    catalogue_media_context,
):
    _, _, db, _, _ = catalogue_media_context
    bundle, _assets, _owner, _targets, old, storage, scope = await prepare(
        catalogue_media_context, keep_source=True
    )
    data = scope.model_dump(mode="json")
    data["preserved_public_media"][0]["media_id"] = str(uuid4())
    # The source legacy slots do not have to mirror the production image IDs.
    # They are checked against their own explicit source baseline, never synced.
    target_only = ReviewedMediaScope.model_validate(data)
    async with db.sessions.begin() as s:
        await s.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        exported, _ = await export_reviewed_media_append(
            s, scope=target_only, preserved_source_media_by_item=old, storage=storage
        )
        assert exported.preserved_public_media == target_only.preserved_public_media
    dependency = scope.catalogue_items[0]
    async with db.sessions.begin() as s:
        await s.execute(
            update(CatalogueItem)
            .where(CatalogueItem.id == dependency.item_id)
            .values(description_en="Source-only unreviewed difference")
        )
    data = scope.model_dump(mode="json")
    async with db.sessions() as s:
        metadata = await _reflect(s, [])
        table = metadata.tables["catalogue_items"]
        actual = (
            (await s.execute(select(table).where(table.c.id == dependency.item_id)))
            .mappings()
            .one()
        )
        data["catalogue_items"][0]["expected_source_item_row_sha256"] = canonical_item_row_sha256(
            actual
        )
    changed = ReviewedMediaScope.model_validate(data)
    async with db.sessions.begin() as s:
        await s.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        with pytest.raises(SelectiveAppendError, match="SOURCE_TARGET_PROJECTION_CHANGED"):
            await export_reviewed_media_append(
                s, scope=changed, preserved_source_media_by_item=old, storage=storage
            )


@pytest.mark.integration
async def test_real_factory_reverse_fk_cannot_enter_manual_image_package(catalogue_media_context):
    from scale_model_collection.models import (
        CatalogueIllustrationAttempt,
        CatalogueIllustrationJob,
        CatalogueItemMediaSelection,
    )

    _, _, db, _, _ = catalogue_media_context
    bundle, _assets, _owner, targets, old, storage, scope = await prepare(
        catalogue_media_context, keep_source=True
    )
    native = bundle.rows["catalogue_media"][0]
    media_id = UUID(native["id"])
    async with db.sessions.begin() as s:
        selection = await s.scalar(
            select(CatalogueItemMediaSelection).where(
                CatalogueItemMediaSelection.catalogue_media_id == media_id,
                CatalogueItemMediaSelection.superseded_at.is_(None),
            )
        )
        assert selection.illustration_attempt_id is None
        job = CatalogueIllustrationJob(
            prototype_key="reviewed-media-factory-" + uuid4().hex,
            canonical_name="Synthetic factory fixture",
            normalized_identity="synthetic factory fixture",
            identity_confidence="exact",
            target_granularity="base_vehicle",
            status="planned",
            manifest_version="synthetic",
            planner_version="synthetic",
            search_plan_json={},
            discovery_diagnostics_json={},
        )
        s.add(job)
        await s.flush()
        s.add(
            CatalogueIllustrationAttempt(
                illustration_job_id=job.id,
                attempt_number=1,
                provider="synthetic",
                model="synthetic",
                template_version="synthetic",
                candidate_storage_key=f"catalogue-illustration/candidates/{job.id}/attempt-1.png",
                candidate_checksum=bytes.fromhex(native["content_sha256"]["hex"]),
                byte_size=native["byte_size"],
                width=native["width"],
                height=native["height"],
                mime_type=native["detected_media_type"],
                correction_instructions_json=[],
                candidate_qa_json={"recommendation": "pass"},
                qa_recommendation="pass",
                catalogue_media_id=media_id,
            )
        )
        await s.flush()
        assert media_id in {
            row[0].id
            for row in (
                await public_rows_from_cohort_publications(s, targets, derivative_kind="detail")
            ).values()
        }
    async with db.sessions.begin() as s:
        await s.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        with pytest.raises(SelectiveAppendError, match="FACTORY_SOURCE_NOT_ALLOWED"):
            await export_reviewed_media_append(
                s, scope=scope, preserved_source_media_by_item=old, storage=storage
            )


@pytest.mark.integration
async def test_late_sql_failure_retains_only_journaled_new_objects_without_adoption(
    catalogue_media_context, tmp_path
):
    import json

    from sqlalchemy.exc import IntegrityError

    from scale_model_collection.catalogue_reviewed_media_append import (
        inspect_reviewed_media_orphan_journal,
    )

    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, _targets, _old, storage, _scope = await prepare(catalogue_media_context)
    before = await hashes(db, bundle)
    objects = dict(storage.objects)
    async with db.sessions.begin() as s:
        await s.execute(
            text(
                "ALTER TABLE audit_events ADD CONSTRAINT ck_reviewed_media_fixture_reject CHECK(action != 'catalogue.reviewed_media_append.applied')"
            )
        )
    try:
        plan = await planned(db, bundle, owner)
        journal = tmp_path / "orphans.jsonl"
        with pytest.raises(IntegrityError):
            await apply(db, bundle, assets, owner, storage, journal, plan)
        assert await hashes(db, bundle) == before and all(
            storage.objects[k] == v for k, v in objects.items()
        )
        assert set(storage.objects) - set(objects) == {obj.key for obj in bundle.objects}
        async with db.sessions.begin() as s:
            await s.execute(text("SET TRANSACTION READ ONLY"))
            recovery = await inspect_reviewed_media_orphan_journal(
                s,
                bundle,
                journal_path=journal,
                expected_journal_sha256=hashlib.sha256(journal.read_bytes()).hexdigest(),
                expected_target_identity={
                    "environment": "test",
                    "database": "smc_reviewed_catalogue_media_test",
                    "bucket": "reviewed-media-test",
                },
                storage=storage,
            )
        assert set(recovery["eligible_for_explicit_manual_removal"]) == {
            obj.key for obj in bundle.objects
        }
        assert recovery["automatic_removal_or_adoption_performed"] is False
        assert (
            len(
                [
                    r
                    for r in map(json.loads, journal.read_text().splitlines())
                    if r["event"] == "put_verified"
                ]
            )
            == 8
        )
        with pytest.raises(SelectiveAppendError, match="RESERVED_OBJECT_ALREADY_EXISTS"):
            await apply(db, bundle, assets, owner, storage, tmp_path / "no-adopt.jsonl", plan)
        assert not (tmp_path / "no-adopt.jsonl").exists()
    finally:
        async with db.sessions.begin() as s:
            await s.execute(
                text("ALTER TABLE audit_events DROP CONSTRAINT ck_reviewed_media_fixture_reject")
            )


@pytest.mark.integration
async def test_sql_reservations_block_competing_item_and_media_writers_before_any_put(
    catalogue_media_context, tmp_path
):
    from sqlalchemy import insert
    from sqlalchemy.exc import OperationalError

    from scale_model_collection.catalogue_selective_append import project_row

    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, targets, _old, initial, _scope = await prepare(catalogue_media_context)

    class ReservedStorage(MemoryStorage):
        checked = False

        async def put(self, *, key, body, content_type):
            if not self.checked:
                self.checked = True
                for kind in [
                    "existing_item",
                    "catalogue_media",
                    "catalogue_media_derivatives",
                    "catalogue_item_media_selections",
                    "catalogue_item_media_decisions",
                    "catalogue_media_item_publications",
                ]:
                    with pytest.raises(OperationalError):
                        async with db.sessions.begin() as other:
                            await other.execute(text("SET LOCAL lock_timeout='100ms'"))
                            if kind == "existing_item":
                                await other.execute(
                                    select(CatalogueItem.id)
                                    .where(CatalogueItem.id == targets[0])
                                    .with_for_update()
                                )
                            else:
                                metadata = await _reflect(other, [])
                                table = metadata.tables[kind]
                                await other.execute(
                                    insert(table).values(**project_row(table, bundle.rows[kind][0]))
                                )
            await super().put(key=key, body=body, content_type=content_type)

    storage = ReservedStorage()
    storage.objects.update(initial.objects)
    plan = await planned(db, bundle, owner)
    before = await hashes(db, bundle)
    await apply(db, bundle, assets, owner, storage, tmp_path / "reserved.jsonl", plan)
    assert storage.checked and await hashes(db, bundle) == before


@pytest.mark.integration
async def test_same_item_graph_and_rewritten_cross_item_checkpoints_are_rejected(
    catalogue_media_context,
):
    """Even valid rewritten publication hashes cannot change the manifest's Item binding."""
    from sqlalchemy import insert

    from scale_model_collection.catalogue_media_review import selection_fingerprint
    from scale_model_collection.catalogue_reviewed_media_append import _current_public
    from scale_model_collection.catalogue_selective_append import project_row

    _, _, db, _, _ = catalogue_media_context
    bundle, _assets, owner, targets, _old, storage, _scope = await prepare(catalogue_media_context)
    media_by_item = {row["catalogue_item_id"]: row for row in bundle.rows["catalogue_media"]}
    swapped = {
        str(targets[0]): media_by_item[str(targets[1])],
        str(targets[1]): media_by_item[str(targets[0])],
    }
    data = bundle.model_dump(mode="json")
    for name in MEDIA_TABLE_ORDER[2:]:
        for checkpoint in data["rows"][name]:
            other = swapped[checkpoint["catalogue_item_id"]]
            checkpoint["catalogue_media_id"] = other["id"]
            checkpoint["content_sha256"] = other["content_sha256"]
            checkpoint["selection_fingerprint"] = {
                "hex": selection_fingerprint(
                    item_id=UUID(checkpoint["catalogue_item_id"]),
                    media_id=UUID(other["id"]),
                    attempt_id=None,
                    content_sha256=bytes.fromhex(other["content_sha256"]["hex"]),
                ).hex()
            }
    with pytest.raises(ValueError, match="same Item"):
        ReviewedMediaAppendBundle.model_validate(data)
    for field, table in [
        ("selection_id", "catalogue_item_media_selections"),
        ("decision_id", "catalogue_item_media_decisions"),
    ]:
        wrong = bundle.model_dump(mode="json")
        rows = wrong["rows"][table]
        pub = wrong["rows"]["catalogue_media_item_publications"][0]
        pub[field] = next(
            row["id"] for row in rows if row["catalogue_item_id"] != pub["catalogue_item_id"]
        )
        with pytest.raises(ValueError, match="same-Item"):
            ReviewedMediaAppendBundle.model_validate(wrong)
    before = await hashes(db, bundle)
    objects = dict(storage.objects)

    class RollbackProbe(Exception):
        pass

    with pytest.raises(RollbackProbe):
        async with db.sessions.begin() as s:
            metadata = await _reflect(s, [])
            # Insert the corrupted relational graph only as an uncommitted
            # dedicated-test fixture. Rebuild decisions/publications through
            # their actual normal domain fingerprinting routines.
            for name in MEDIA_TABLE_ORDER[:2]:
                table = metadata.tables[name]
                for row in bundle.rows[name]:
                    await s.execute(insert(table).values(**project_row(table, row)))
            table = metadata.tables["catalogue_item_media_selections"]
            for row in data["rows"]["catalogue_item_media_selections"]:
                await s.execute(insert(table).values(**project_row(table, row)))
            for item_id in targets:
                other = swapped[str(item_id)]
                fingerprint = selection_fingerprint(
                    item_id=item_id,
                    media_id=UUID(other["id"]),
                    attempt_id=None,
                    content_sha256=bytes.fromhex(other["content_sha256"]["hex"]),
                )
                item = await s.get(CatalogueItem, item_id)
                await set_item_decision(
                    s,
                    item_id=item_id,
                    expected_fingerprint=fingerprint,
                    expected_item_lock_version=item.lock_version,
                    decision="suitable",
                    comment="Synthetic negative fixture only",
                    reviewer_user_id=owner,
                    decision_source="owner",
                )
                readiness = await item_publication_readiness(s, item_id)
                assert readiness.ready, readiness.blockers
                await publish_item(
                    s,
                    item_id=item_id,
                    expected_readiness_fingerprint=readiness.publication_fingerprint,
                    publisher_user_id=owner,
                )
            public = await public_rows_from_cohort_publications(
                s, targets, derivative_kind="detail"
            )
            assert all(str(public[item][0].id) == swapped[str(item)]["id"] for item in targets)
            with pytest.raises(SelectiveAppendError, match="PUBLIC_CHECKPOINT_NOT_CURRENT"):
                await _current_public(s, bundle)
            raise RollbackProbe
    assert await hashes(db, bundle) == before and storage.objects == objects
