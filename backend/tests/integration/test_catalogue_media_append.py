"""Only new media may fill an already-existing empty AVD image slot."""

import hashlib
from io import BytesIO
from uuid import UUID, uuid4

import pytest
from PIL import Image
from sqlalchemy import delete, func, select, text
from tests.integration.test_catalogue_media import _approve_candidate, _submit
from tests.integration.test_catalogue_selective_append import published_media_bundle
from tests.integration.test_p2_3a_migration import _alembic
from tests.integration.test_private_media import MemoryStorage
from tests.schema_head import EXPECTED_RELEASE_SCHEMA_HEAD

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_media_append import (
    AUDIT_ACTION,
    MEDIA_TABLE_ORDER,
    MediaAppendBundle,
    apply_media_append,
    catalogue_rows_sha256,
    preview_media_append,
)
from scale_model_collection.catalogue_media_append_export import (
    existing_media_item,
    export_media_append,
)
from scale_model_collection.catalogue_media_review import (
    item_publication_readiness,
    public_rows_from_cohort_publications,
    publish_item,
    select_item_media,
    set_item_decision,
)
from scale_model_collection.catalogue_selective_append import (
    SelectiveAppendError,
    _protected_hashes,
    _reflect,
)
from scale_model_collection.models import AuditEvent, CatalogueItem, CatalogueMedia

pytest_plugins = ("tests.integration.test_catalogue_media",)


async def prepare(context, *, keep_source=False):
    collector, reviewer, db, settings, source_storage = context
    initial, owner, unrelated, _ = await published_media_bundle(context, keep_source=True)
    target_id = next(iter(initial.sku_to_item_id.values()))
    # A previously published image on another Item must remain exactly untouched.
    async with db.sessions.begin() as s:
        old = await CatalogueMutationService(s).create_item(
            manufacturer_id=initial.manufacturer_id,
            name="Untouched illustrated release",
            article_number="OLDKIT",
        )
        old_id = old.id
    headers = {
        "Origin": "http://testserver",
        "Content-Type": "application/json",
        settings.csrf_header_name: collector.cookies[settings.csrf_cookie_name],
    }
    reviewer_headers = {
        "Origin": "http://testserver",
        "Content-Type": "application/json",
        settings.csrf_header_name: reviewer.cookies[settings.csrf_cookie_name],
    }
    body = BytesIO()
    Image.new("RGB", (1536, 1024), "grey").save(body, format="JPEG")
    submitted = await _submit(
        collector,
        db,
        settings,
        source_storage,
        headers,
        old_id,
        body.getvalue(),
        rights={
            "rights_basis": "generated",
            "rights_confirmed": True,
            "evidence_note": "Owned synthetic previous illustration",
        },
        content_kind="prototype_illustration",
        prototype_granularity="base_vehicle",
    )
    await _approve_candidate(reviewer, reviewer_headers, submitted)
    async with db.sessions.begin() as s:
        selection = await select_item_media(
            s, item_id=old_id, media_id=UUID(submitted["id"]), selected_by_user_id=owner
        )
        item = await s.get(CatalogueItem, old_id)
        await set_item_decision(
            s,
            item_id=old_id,
            expected_fingerprint=selection.selection_fingerprint,
            expected_item_lock_version=item.lock_version,
            decision="suitable",
            comment="Keep previous exact image",
            reviewer_user_id=owner,
            decision_source="owner",
        )
        ready = await item_publication_readiness(s, old_id)
        assert ready.ready, ready.blockers
        await publish_item(
            s,
            item_id=old_id,
            expected_readiness_fingerprint=ready.publication_fingerprint,
            publisher_user_id=owner,
        )
    async with db.sessions.begin() as s:
        await s.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        metadata = await _reflect(s, [])
        table = metadata.tables["catalogue_items"]
        canonical = (
            (
                await s.execute(
                    select(table).where(table.c.manufacturer_id == initial.manufacturer_id)
                )
            )
            .mappings()
            .all()
        )
        by_id = {row["id"]: row for row in canonical}
        public = await public_rows_from_cohort_publications(
            s, list(by_id), derivative_kind="detail"
        )
        assert len(public) == 2
        original = public[target_id][0]
        previous = public[old_id][0]
        preserved = {old_id: (previous.id, previous.content_sha256.hex())}
        bundle, assets = await export_media_append(
            s,
            manufacturer_id=initial.manufacturer_id,
            expected_catalogue_item_count=len(canonical),
            expected_catalogue_sha256=catalogue_rows_sha256(list(canonical)),
            baseline_items=[existing_media_item(by_id[target_id])],
            expected_new_media_sha256_by_item={target_id: original.content_sha256.hex()},
            preserved_public_media_by_item=preserved,
            root_review_sha256="c" * 64,
            storage=source_storage,
            target_revision=EXPECTED_RELEASE_SCHEMA_HEAD,
        )
    if keep_source:
        return bundle, assets, owner, target_id, old_id, preserved, source_storage
    # Only new media rows disappear to model a separate target with existing Items.
    async with db.sessions.begin() as s:
        metadata = await _reflect(s, [])
        for name in reversed(MEDIA_TABLE_ORDER):
            table = metadata.tables[name]
            await s.execute(
                delete(table).where(table.c.id.in_([UUID(row["id"]) for row in bundle.rows[name]]))
            )
    target_storage = MemoryStorage()
    new_keys = {obj.key for obj in bundle.objects}
    target_storage.objects = {
        key: value for key, value in source_storage.objects.items() if key not in new_keys
    }
    return bundle, assets, owner, target_id, old_id, preserved, target_storage


async def planned(db, bundle, owner):
    async with db.sessions() as s:
        return await preview_media_append(s, bundle, owner_id=owner)


async def hashes(db, bundle):
    async with db.sessions() as s:
        return await _protected_hashes(s, await _reflect(s, []), bundle)


async def apply(db, bundle, assets, owner, storage, journal, expected):
    async with db.sessions.begin() as s:
        return await apply_media_append(
            s,
            bundle,
            owner_id=owner,
            expected_plan_sha256=expected,
            storage=storage,
            assets=assets,
            journal_path=journal,
            target_identity={
                "environment": "test",
                "database": "smc_avd_media_append_test",
                "bucket": "test-media-append",
            },
        )


@pytest.mark.integration
async def test_existing_item_gets_new_public_image_without_changing_old_data(
    catalogue_media_context, tmp_path
):
    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, target, old, preserved, storage = await prepare(catalogue_media_context)
    from tests.integration.test_private_media import _create_item, _headers

    from scale_model_collection.models import CollectionItem

    collector = catalogue_media_context[0]
    private_id = await _create_item(
        collector, await _headers(collector), "Private untouched specimen"
    )
    storage.objects["private-fixture/retained-original"] = (
        b"private specimen pixels never enter Catalogue"
    )
    before = await hashes(db, bundle)
    old_objects = dict(storage.objects)
    plan = await planned(db, bundle, owner)
    await apply(db, bundle, assets, owner, storage, tmp_path / "append.jsonl", plan.plan_sha256)
    assert await hashes(db, bundle) == before
    assert all(storage.objects[key] == value for key, value in old_objects.items())
    async with db.sessions() as s:
        public = await public_rows_from_cohort_publications(
            s, [target, old], derivative_kind="detail"
        )
        assert set(public) == {target, old}
        assert (
            public[old][0].id == preserved[old][0]
            and public[old][0].content_sha256.hex() == preserved[old][1]
        )
        assert await s.scalar(select(func.count()).select_from(CatalogueItem)) == 3
        assert (await s.get(CollectionItem, UUID(private_id))).name == "Private untouched specimen"
        audit = await s.scalar(select(AuditEvent).where(AuditEvent.action == AUDIT_ACTION))
        assert audit.actor_user_id == owner and audit.metadata_json["existing_item_rows_unchanged"]
        media = await s.get(CatalogueMedia, UUID(bundle.rows["catalogue_media"][0]["id"]))
        assert media.submitter_user_id is None and media.reviewer_user_id is None
    repeated = await planned(db, bundle, owner)
    assert repeated.already_applied
    prior = dict(storage.objects)
    await apply(
        db, bundle, assets, owner, storage, tmp_path / "unused-retry.jsonl", repeated.plan_sha256
    )
    assert storage.objects == prior and not (tmp_path / "unused-retry.jsonl").exists()
    async with db.sessions() as s:
        assert (
            await s.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(AuditEvent.action == AUDIT_ACTION)
            )
            == 1
        )


@pytest.mark.integration
@pytest.mark.parametrize("bad", ["wrong_sku", "stale_item", "stale_rights", "stale_publication"])
async def test_stale_or_wrong_existing_state_cannot_install_objects(
    catalogue_media_context, tmp_path, bad
):
    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, target, _old, _preserved, storage = await prepare(
        catalogue_media_context
    )
    data = bundle.model_dump(mode="json")
    if bad == "wrong_sku":
        data["items"][0]["sku"] = "DIFFERENTKIT"
    elif bad == "stale_item":
        async with db.sessions.begin() as s:
            (
                await s.get(CatalogueItem, target)
            ).display_name_en = "Intervening legitimate Owner title"
    elif bad == "stale_rights":
        data["rows"]["catalogue_media"][0]["evidence_note"] = "Unreviewed replacement rights"
    else:
        data["rows"]["catalogue_media_item_publications"][0]["item_facts_fingerprint"] = {
            "hex": "0" * 64
        }
    bundle = MediaAppendBundle.model_validate(data)
    before = await hashes(db, bundle)
    objects = dict(storage.objects)
    with pytest.raises(SelectiveAppendError):
        plan = await planned(db, bundle, owner)
        await apply(
            db, bundle, assets, owner, storage, tmp_path / "forbidden.jsonl", plan.plan_sha256
        )
    assert await hashes(db, bundle) == before and storage.objects == objects
    assert not (tmp_path / "forbidden.jsonl").exists()


@pytest.mark.integration
async def test_existing_pending_slot_and_uuid_collision_are_not_adopted(
    catalogue_media_context, tmp_path
):
    collector, _, db, settings, _ = catalogue_media_context
    bundle, assets, owner, target, _old, _preserved, storage = await prepare(
        catalogue_media_context
    )
    # Normal authenticated upload allocates a pending candidate in the target slot.
    await collector.get("/api/v1/auth/csrf")
    response = await collector.post(
        f"/api/v1/catalogue/media/items/{target}/upload-intent",
        json={
            "filename": "pending.jpg",
            "media_type": "image/jpeg",
            "content_kind": "prototype_illustration",
            "prototype_granularity": "base_vehicle",
        },
        headers={
            "Origin": "http://testserver",
            settings.csrf_header_name: collector.cookies[settings.csrf_cookie_name],
        },
    )
    assert response.status_code == 201, response.text
    before = await hashes(db, bundle)
    original = dict(storage.objects)
    with pytest.raises(SelectiveAppendError, match="TARGET_OCCUPIED"):
        await planned(db, bundle, owner)
    assert await hashes(db, bundle) == before and storage.objects == original


@pytest.mark.integration
async def test_existing_other_media_uuid_cannot_be_reused(catalogue_media_context, tmp_path):
    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, _target, old, _preserved, storage = await prepare(
        catalogue_media_context
    )
    async with db.sessions() as s:
        metadata = await _reflect(s, [])
        derivative = metadata.tables["catalogue_media_derivatives"]
        media = metadata.tables["catalogue_media"]
        existing_id = await s.scalar(
            select(derivative.c.id)
            .join(media, media.c.id == derivative.c.catalogue_media_id)
            .where(media.c.catalogue_item_id == old)
            .limit(1)
        )
    data = bundle.model_dump(mode="json")
    data["rows"]["catalogue_media_derivatives"][0]["id"] = str(existing_id)
    bundle = MediaAppendBundle.model_validate(data)
    before = await hashes(db, bundle)
    with pytest.raises(SelectiveAppendError, match="UUID_ALREADY_EXISTS"):
        await planned(db, bundle, owner)
    assert await hashes(db, bundle) == before


@pytest.mark.integration
@pytest.mark.parametrize("equal", [False, True])
async def test_any_existing_object_blocks_reserved_install(
    catalogue_media_context, tmp_path, equal
):
    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, _target, _old, _preserved, storage = await prepare(
        catalogue_media_context
    )
    plan = await planned(db, bundle, owner)
    obj = bundle.objects[-1]
    storage.objects[obj.key] = assets[obj.asset_path] if equal else b"pre-existing protected bytes"
    original = dict(storage.objects)
    before = await hashes(db, bundle)
    with pytest.raises(SelectiveAppendError, match="RESERVED_OBJECT_ALREADY_EXISTS"):
        await apply(db, bundle, assets, owner, storage, tmp_path / "never.jsonl", plan.plan_sha256)
    assert await hashes(db, bundle) == before and storage.objects == original
    assert not (tmp_path / "never.jsonl").exists()


@pytest.mark.integration
async def test_late_constraint_failure_leaves_only_journaled_new_orphans(
    catalogue_media_context, tmp_path
):
    from sqlalchemy.exc import IntegrityError

    from scale_model_collection.catalogue_media_append import inspect_media_orphan_journal

    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, _target, _old, _preserved, storage = await prepare(
        catalogue_media_context
    )
    original = dict(storage.objects)
    before = await hashes(db, bundle)
    async with db.sessions.begin() as s:
        await s.execute(
            text(
                "ALTER TABLE audit_events ADD CONSTRAINT ck_media_append_fixture_reject CHECK(action != 'catalogue.media_append.applied')"
            )
        )
    try:
        plan = await planned(db, bundle, owner)
        journal = tmp_path / "orphans.jsonl"
        with pytest.raises(IntegrityError):
            await apply(db, bundle, assets, owner, storage, journal, plan.plan_sha256)
        assert await hashes(db, bundle) == before
        assert all(storage.objects[key] == value for key, value in original.items())
        assert set(storage.objects) - set(original) == {obj.key for obj in bundle.objects}
        async with db.sessions.begin() as s:
            await s.execute(text("SET TRANSACTION READ ONLY"))
            recovery = await inspect_media_orphan_journal(
                s,
                bundle,
                journal_path=journal,
                expected_journal_sha256=hashlib.sha256(journal.read_bytes()).hexdigest(),
                expected_target_identity={
                    "environment": "test",
                    "database": "smc_avd_media_append_test",
                    "bucket": "test-media-append",
                },
                storage=storage,
            )
        assert set(recovery["eligible_for_explicit_manual_removal"]) == {
            obj.key for obj in bundle.objects
        }
        assert recovery["automatic_removal_or_adoption_performed"] is False
        with pytest.raises(SelectiveAppendError, match="RESERVED_OBJECT_ALREADY_EXISTS"):
            await apply(
                db, bundle, assets, owner, storage, tmp_path / "no-adoption.jsonl", plan.plan_sha256
            )
        assert not (tmp_path / "no-adoption.jsonl").exists()
    finally:
        async with db.sessions.begin() as s:
            await s.execute(
                text("ALTER TABLE audit_events DROP CONSTRAINT ck_media_append_fixture_reject")
            )


@pytest.mark.integration
async def test_real_current_schema_media_to_existing_0080_items(
    catalogue_media_migration_context, tmp_path
):
    _, _, db, settings, _ = catalogue_media_migration_context
    database_url = settings.database_url.get_secret_value()
    bundle, assets, owner, target, old, preserved, storage = await prepare(
        catalogue_media_migration_context
    )
    data = bundle.model_dump(mode="json")
    data["target_revision"] = "20261117_0080"
    bundle = MediaAppendBundle.model_validate(data)
    await db.dispose()
    try:
        downgraded = await _alembic(database_url, "downgrade", "20261117_0080")
        assert downgraded.returncode == 0, downgraded.stderr
        before = await hashes(db, bundle)
        plan = await planned(db, bundle, owner)
        await apply(db, bundle, assets, owner, storage, tmp_path / "0080.jsonl", plan.plan_sha256)
        assert await hashes(db, bundle) == before
        async with db.sessions() as s:
            public = await public_rows_from_cohort_publications(
                s, [target, old], derivative_kind="detail"
            )
            assert set(public) == {target, old} and public[old][0].id == preserved[old][0]
    finally:
        await db.dispose()
        restored = await _alembic(database_url, "upgrade", "head")
        assert restored.returncode == 0, restored.stderr


@pytest.mark.integration
async def test_item_and_media_uuid_reservations_block_competing_writers(
    catalogue_media_context, tmp_path
):
    from sqlalchemy import insert
    from sqlalchemy.exc import OperationalError

    from scale_model_collection.catalogue_selective_append import project_row

    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, target, _old, _preserved, storage = await prepare(
        catalogue_media_context
    )
    plan = await planned(db, bundle, owner)

    class ReservedStorage(MemoryStorage):
        checked = False

        async def put(self, *, key, body, content_type):
            if not self.checked:
                self.checked = True
                for kind in ["existing_item", "new_media"]:
                    with pytest.raises(OperationalError):
                        async with db.sessions.begin() as competing:
                            await competing.execute(text("SET LOCAL lock_timeout='100ms'"))
                            if kind == "existing_item":
                                await competing.execute(
                                    select(CatalogueItem.id)
                                    .where(CatalogueItem.id == target)
                                    .with_for_update()
                                )
                            else:
                                metadata = await _reflect(competing, [])
                                table = metadata.tables["catalogue_media"]
                                await competing.execute(
                                    insert(table).values(
                                        **project_row(table, bundle.rows["catalogue_media"][0])
                                    )
                                )
            await super().put(key=key, body=body, content_type=content_type)

    locked = ReservedStorage()
    locked.objects = dict(storage.objects)
    await apply(db, bundle, assets, owner, locked, tmp_path / "reserved.jsonl", plan.plan_sha256)
    assert locked.checked


@pytest.mark.integration
async def test_private_change_requires_new_plan_and_heartbeat_does_not(
    catalogue_media_context, tmp_path
):
    from uuid import uuid4

    from scale_model_collection.jobs import register_worker, update_worker_state
    from scale_model_collection.models import User, WorkerState

    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, _target, _old, _preserved, storage = await prepare(
        catalogue_media_context
    )
    worker = "media-append-" + str(uuid4())
    async with db.sessions.begin() as s:
        await register_worker(s, worker_id=worker)
    plan = await planned(db, bundle, owner)
    async with db.sessions.begin() as s:
        assert await update_worker_state(s, worker_id=worker, state=WorkerState.RUNNING)
    unchanged = await planned(db, bundle, owner)
    assert plan.plan_sha256 == unchanged.plan_sha256
    async with db.sessions.begin() as s:
        (await s.get(User, owner)).preferred_currency = "USD"
    prior = dict(storage.objects)
    with pytest.raises(SelectiveAppendError, match="PLAN_CHANGED"):
        await apply(
            db,
            bundle,
            assets,
            owner,
            storage,
            tmp_path / "no-private-overwrite.jsonl",
            plan.plan_sha256,
        )
    async with db.sessions() as s:
        assert (await s.get(User, owner)).preferred_currency == "USD"
    assert storage.objects == prior and not (tmp_path / "no-private-overwrite.jsonl").exists()


@pytest.mark.integration
@pytest.mark.parametrize(
    "bad",
    [
        "new_checksum",
        "old_checksum",
        "omitted_old_scope",
        "source_item",
        "not_repeatable",
        "not_readonly",
        "changed_original_bytes",
    ],
)
async def test_source_export_requires_frozen_reviews_old_images_and_one_snapshot(
    catalogue_media_context, bad
):
    _, _, db, _, _ = catalogue_media_context
    bundle, _assets, _owner, target, _old, preserved, storage = await prepare(
        catalogue_media_context, keep_source=True
    )
    expected = {target: bundle.rows["catalogue_media"][0]["content_sha256"]["hex"]}
    if bad == "new_checksum":
        expected[target] = "0" * 64
    elif bad == "old_checksum":
        preserved = {item: (media, "0" * 64) for item, (media, _sha) in preserved.items()}
    elif bad == "omitted_old_scope":
        preserved = {}
    elif bad == "source_item":
        async with db.sessions.begin() as s:
            (await s.get(CatalogueItem, target)).display_name_en = "Changed after approved baseline"
    elif bad == "changed_original_bytes":
        key = bundle.rows["catalogue_media"][0]["original_storage_key"]
        storage.objects[key] = b"unreviewed different source bytes"
    from pydantic import ValidationError

    with pytest.raises((SelectiveAppendError, ValidationError)):
        async with db.sessions.begin() as s:
            if bad == "not_repeatable":
                await s.execute(text("SET TRANSACTION READ ONLY"))
            elif bad == "not_readonly":
                await s.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ WRITE"))
            else:
                await s.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            await export_media_append(
                s,
                manufacturer_id=bundle.manufacturer_id,
                expected_catalogue_item_count=bundle.expected_catalogue_item_count,
                expected_catalogue_sha256=bundle.expected_catalogue_sha256,
                baseline_items=bundle.items,
                expected_new_media_sha256_by_item=expected,
                preserved_public_media_by_item=preserved,
                root_review_sha256=bundle.root_review_sha256,
                storage=storage,
                target_revision=EXPECTED_RELEASE_SCHEMA_HEAD,
            )


@pytest.mark.integration
async def test_previously_published_image_pin_cannot_be_changed_or_silently_ignored(
    catalogue_media_context, tmp_path
):
    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, _target, _old, _preserved, storage = await prepare(
        catalogue_media_context
    )
    data = bundle.model_dump(mode="json")
    data["preserved_public_media"][0]["content_sha256"] = "0" * 64
    changed = MediaAppendBundle.model_validate(data)
    before = await hashes(db, changed)
    original = dict(storage.objects)
    with pytest.raises(SelectiveAppendError, match="PREVIOUS_PUBLIC_IMAGE_CHANGED"):
        await planned(db, changed, owner)
    assert await hashes(db, changed) == before and storage.objects == original


@pytest.mark.integration
async def test_export_rejects_factory_media_with_explicit_manual_selection(catalogue_media_context):
    """The real reverse FK survives manual selection's intentional attempt_id=None."""
    from scale_model_collection.models import (
        CatalogueIllustrationAttempt,
        CatalogueIllustrationJob,
        CatalogueItemMediaSelection,
    )

    bundle, _assets, _owner, target, _old, preserved, storage = await prepare(
        catalogue_media_context, keep_source=True
    )
    _collector, _reviewer, db, _settings, _storage = catalogue_media_context
    native = bundle.rows["catalogue_media"][0]
    media_id = UUID(native["id"])
    async with db.sessions.begin() as s:
        selection = await s.scalar(
            select(CatalogueItemMediaSelection).where(
                CatalogueItemMediaSelection.catalogue_media_id == media_id,
                CatalogueItemMediaSelection.superseded_at.is_(None),
            )
        )
        assert selection is not None and selection.illustration_attempt_id is None
        job = CatalogueIllustrationJob(
            prototype_key="media-append-factory-rejection-" + uuid4().hex,
            canonical_name="Synthetic AVD factory fixture",
            normalized_identity="synthetic avd factory fixture",
            identity_confidence="exact",
            target_granularity="base_vehicle",
            status="planned",
            manifest_version="synthetic-fixture",
            planner_version="synthetic-fixture",
            search_plan_json={},
            discovery_diagnostics_json={},
        )
        s.add(job)
        await s.flush()
        attempt = CatalogueIllustrationAttempt(
            illustration_job_id=job.id,
            attempt_number=1,
            provider="synthetic-fixture",
            model="synthetic-fixture",
            template_version="synthetic-fixture",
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
        s.add(attempt)
        await s.flush()
        # The source remains normally published: selection flags cannot detect
        # this provenance boundary. The reverse relation must reject the export.
        public = await public_rows_from_cohort_publications(s, [target], derivative_kind="detail")
        assert public[target][0].id == media_id
    async with db.sessions.begin() as s:
        await s.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        with pytest.raises(SelectiveAppendError, match="FACTORY_SOURCE_NOT_ALLOWED"):
            await export_media_append(
                s,
                manufacturer_id=bundle.manufacturer_id,
                expected_catalogue_item_count=bundle.expected_catalogue_item_count,
                expected_catalogue_sha256=bundle.expected_catalogue_sha256,
                baseline_items=bundle.items,
                expected_new_media_sha256_by_item={target: native["content_sha256"]["hex"]},
                preserved_public_media_by_item=preserved,
                root_review_sha256=bundle.root_review_sha256,
                storage=storage,
                target_revision=bundle.target_revision,
            )
